"""A forgotten password over HTTP (Stage MR; R1.2 reopened): ask for a link, use it once.

Against real PostgreSQL, because the guarantees are transactional: a link is stored only as a
hash, works once (a row lock), expires, retires the account's earlier links, holds back a second
email while it still works, and using it moves ``password_changed_at``, revokes every cookie
session and writes ``auth.password_changed`` -- in one commit. The mailer is replaced by a
recorder; nothing is sent anywhere.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Iterator
from urllib.parse import parse_qs, urlparse

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker

from app.api.deps import get_mailer
from app.core.config import Settings
from app.notifications.email import OutgoingEmail
from app.services.password_reset import INVALID_LINK_MESSAGE
from tests.integration.conftest import TEST_PASSWORD, create_test_app, requires_postgres

pytestmark = requires_postgres

EMAIL = "forgetful@example.test"
NEW_PASSWORD = "a-brand-new-passphrase-42"
RESET = "/api/v1/auth/password-reset"
CONFIRM = "/api/v1/auth/password-reset/confirm"
#: The default cooldown, which these suites run with.
COOLDOWN = Settings.model_fields["password_reset_cooldown_seconds"].default


class Recorder:
    """Stands where the mailer would, and keeps what it was asked to send."""

    def __init__(self) -> None:
        self.sent: list[OutgoingEmail] = []

    def send(self, message: OutgoingEmail) -> None:
        self.sent.append(message)


@pytest.fixture
def outbox() -> Recorder:
    return Recorder()


@pytest.fixture
def client(engine: Engine, outbox: Recorder) -> Iterator[TestClient]:
    app = create_test_app(engine, public_app_url="https://hotel.example.test")
    app.dependency_overrides[get_mailer] = lambda: outbox
    test_client = TestClient(app)
    registered = test_client.post(
        "/api/v1/auth/register",
        json={"email": EMAIL, "password": TEST_PASSWORD, "full_name": "Ada Forgetful"},
    )
    assert registered.status_code == 201, registered.text
    yield test_client
    with sessionmaker(bind=engine, future=True)() as cleanup:
        # TRUNCATE, as the other identity suites do: the audit row a reset writes holds its
        # actor with ON DELETE RESTRICT, so a plain DELETE of the user would be refused.
        cleanup.execute(sa.text("TRUNCATE users RESTART IDENTITY CASCADE"))
        cleanup.commit()


def token_from(message: OutgoingEmail) -> str:
    link = re.search(r"https://\S+", message.text)
    assert link is not None, message.text
    parsed = urlparse(link.group(0))
    assert (parsed.scheme, parsed.netloc, parsed.path) == (
        "https",
        "hotel.example.test",
        "/reset-password",
    )
    return parse_qs(parsed.fragment)["token"][0]


def ask_for_link(client: TestClient, outbox: Recorder, email: str = EMAIL) -> str:
    response = client.post(RESET, json={"email": email})
    assert response.status_code == 202, response.text
    return token_from(outbox.sent[-1])


def age_links(engine: Engine, seconds: int) -> None:
    """Move every link's issue time *seconds* into the past; when each expires is unchanged."""
    with sessionmaker(bind=engine, future=True)() as session:
        session.execute(
            sa.text(
                "UPDATE password_reset_tokens "
                "SET created_at = created_at - make_interval(secs => :seconds)"
            ),
            {"seconds": seconds},
        )
        session.commit()


def login(client: TestClient, password: str) -> int:
    return client.post(
        "/api/v1/auth/login", json={"email": EMAIL, "password": password}
    ).status_code


# --- asking -------------------------------------------------------------------------------------


def test_asking_sends_one_link_to_the_account(client: TestClient, outbox: Recorder) -> None:
    response = client.post(RESET, json={"email": EMAIL})

    assert response.status_code == 202
    assert response.content == b""
    (message,) = outbox.sent
    assert message.to == EMAIL
    assert "Ada Forgetful" in message.text
    assert "30 minutes" in message.text
    assert token_from(message)


def test_the_token_travels_in_the_fragment_never_the_query(
    client: TestClient, outbox: Recorder
) -> None:
    """A browser sends no fragment in any request, so the token reaches no server's access log,
    no proxy and no Referer; a query string would sit in the SPA server's log, still usable."""
    ask_for_link(client, outbox)

    link = re.search(r"https://\S+", outbox.sent[-1].text)
    assert link is not None
    parsed = urlparse(link.group(0))
    assert parsed.query == ""
    assert list(parse_qs(parsed.fragment)) == ["token"]


def test_the_address_is_matched_whatever_its_case(client: TestClient, outbox: Recorder) -> None:
    client.post(RESET, json={"email": "  Forgetful@Example.TEST "})

    assert [message.to for message in outbox.sent] == [EMAIL]


def test_an_unknown_address_gets_the_same_answer_and_no_email(
    client: TestClient, outbox: Recorder
) -> None:
    known = client.post(RESET, json={"email": EMAIL})
    unknown = client.post(RESET, json={"email": "nobody-here@example.test"})

    assert (unknown.status_code, unknown.content) == (known.status_code, known.content)
    assert [message.to for message in outbox.sent] == [EMAIL]


def test_a_disabled_account_gets_the_same_answer_and_no_email(
    client: TestClient, outbox: Recorder, engine: Engine
) -> None:
    with sessionmaker(bind=engine, future=True)() as session:
        session.execute(
            sa.text("UPDATE users SET is_active = false WHERE email = :email"), {"email": EMAIL}
        )
        session.commit()

    response = client.post(RESET, json={"email": EMAIL})

    assert response.status_code == 202
    assert outbox.sent == []


def test_only_the_hash_of_the_link_is_stored(
    client: TestClient, outbox: Recorder, engine: Engine
) -> None:
    token = ask_for_link(client, outbox)

    with sessionmaker(bind=engine, future=True)() as session:
        stored = session.execute(sa.text("SELECT token_hash FROM password_reset_tokens")).scalars()
        hashes = list(stored)

    assert hashes == [hashlib.sha256(token.encode()).hexdigest()]
    assert token not in hashes


@pytest.mark.parametrize("body", [{}, {"email": ""}, {"email": "a@b.c", "role": "owner"}])
def test_a_malformed_request_is_a_422(client: TestClient, body: dict) -> None:
    assert client.post(RESET, json=body).status_code == 422


# --- using the link ------------------------------------------------------------------------------


def test_the_link_sets_a_new_password(client: TestClient, outbox: Recorder) -> None:
    token = ask_for_link(client, outbox)

    response = client.post(CONFIRM, json={"token": token, "new_password": NEW_PASSWORD})

    assert response.status_code == 204, response.text
    assert login(client, NEW_PASSWORD) == 200
    assert login(client, TEST_PASSWORD) == 401


def test_the_link_works_once(client: TestClient, outbox: Recorder) -> None:
    token = ask_for_link(client, outbox)
    client.post(CONFIRM, json={"token": token, "new_password": NEW_PASSWORD})

    again = client.post(CONFIRM, json={"token": token, "new_password": "another-passphrase-99"})

    assert again.status_code == 422
    assert again.json()["error"]["message"] == INVALID_LINK_MESSAGE
    assert login(client, NEW_PASSWORD) == 200


def test_asking_again_retires_the_earlier_link(
    client: TestClient, outbox: Recorder, engine: Engine
) -> None:
    first = ask_for_link(client, outbox)
    age_links(engine, COOLDOWN + 1)
    second = ask_for_link(client, outbox)

    stale = client.post(CONFIRM, json={"token": first, "new_password": NEW_PASSWORD})
    fresh = client.post(CONFIRM, json={"token": second, "new_password": NEW_PASSWORD})

    assert stale.status_code == 422
    assert fresh.status_code == 204


def test_asking_again_at_once_sends_nothing_and_the_first_link_still_works(
    client: TestClient, outbox: Recorder
) -> None:
    """The rate limit counts per client address. This is what stops anyone with a few addresses
    to send from filling one person's inbox -- and the answer does not change."""
    first = ask_for_link(client, outbox)

    again = client.post(RESET, json={"email": EMAIL})

    assert again.status_code == 202
    assert again.content == b""
    assert len(outbox.sent) == 1
    used = client.post(CONFIRM, json={"token": first, "new_password": NEW_PASSWORD})
    assert used.status_code == 204


def test_an_expired_link_does_not_hold_back_a_new_one(
    client: TestClient, outbox: Recorder, engine: Engine
) -> None:
    """Issued a minute ago, well inside the cooldown, but expired: nothing works, so a new link
    goes out at once."""
    ask_for_link(client, outbox)
    with sessionmaker(bind=engine, future=True)() as session:
        session.execute(
            sa.text(
                "UPDATE password_reset_tokens SET created_at = now() - interval '1 minute', "
                "expires_at = now() - interval '1 second'"
            )
        )
        session.commit()

    fresh = ask_for_link(client, outbox)

    assert len(outbox.sent) == 2
    used = client.post(CONFIRM, json={"token": fresh, "new_password": NEW_PASSWORD})
    assert used.status_code == 204


def test_a_used_link_does_not_hold_back_a_new_one(client: TestClient, outbox: Recorder) -> None:
    token = ask_for_link(client, outbox)
    used = client.post(CONFIRM, json={"token": token, "new_password": NEW_PASSWORD})
    assert used.status_code == 204

    ask_for_link(client, outbox)

    assert len(outbox.sent) == 2


def test_an_expired_link_is_refused(client: TestClient, outbox: Recorder, engine: Engine) -> None:
    token = ask_for_link(client, outbox)
    with sessionmaker(bind=engine, future=True)() as session:
        session.execute(
            sa.text(
                "UPDATE password_reset_tokens SET created_at = now() - interval '2 hours', "
                "expires_at = now() - interval '1 hour'"
            )
        )
        session.commit()

    response = client.post(CONFIRM, json={"token": token, "new_password": NEW_PASSWORD})

    assert response.status_code == 422
    assert response.json()["error"]["message"] == INVALID_LINK_MESSAGE
    assert login(client, TEST_PASSWORD) == 200


def test_an_unknown_link_is_refused_with_the_same_message(client: TestClient) -> None:
    response = client.post(CONFIRM, json={"token": "x" * 43, "new_password": NEW_PASSWORD})

    assert response.status_code == 422
    assert response.json()["error"]["message"] == INVALID_LINK_MESSAGE


def test_a_link_for_a_disabled_account_is_refused(
    client: TestClient, outbox: Recorder, engine: Engine
) -> None:
    token = ask_for_link(client, outbox)
    with sessionmaker(bind=engine, future=True)() as session:
        session.execute(
            sa.text("UPDATE users SET is_active = false WHERE email = :email"), {"email": EMAIL}
        )
        session.commit()

    response = client.post(CONFIRM, json={"token": token, "new_password": NEW_PASSWORD})

    assert response.status_code == 422


def test_a_short_new_password_is_refused_and_the_link_survives(
    client: TestClient, outbox: Recorder
) -> None:
    token = ask_for_link(client, outbox)

    short = client.post(CONFIRM, json={"token": token, "new_password": "short"})
    proper = client.post(CONFIRM, json={"token": token, "new_password": NEW_PASSWORD})

    assert short.status_code == 422
    assert proper.status_code == 204


def test_the_reset_signs_out_every_existing_token(client: TestClient, outbox: Recorder) -> None:
    old = client.post("/api/v1/auth/login", json={"email": EMAIL, "password": TEST_PASSWORD})
    bearer = {"Authorization": f"Bearer {old.json()['access_token']}"}
    assert client.get("/api/v1/auth/me", headers=bearer).status_code == 200

    token = ask_for_link(client, outbox)
    client.post(CONFIRM, json={"token": token, "new_password": NEW_PASSWORD})

    assert client.get("/api/v1/auth/me", headers=bearer).status_code == 401


def test_the_reset_revokes_every_cookie_session(
    client: TestClient, outbox: Recorder, engine: Engine
) -> None:
    started = client.post("/api/v1/auth/session", json={"email": EMAIL, "password": TEST_PASSWORD})
    assert started.status_code == 201, started.text

    token = ask_for_link(client, outbox)
    client.post(CONFIRM, json={"token": token, "new_password": NEW_PASSWORD})

    with sessionmaker(bind=engine, future=True)() as session:
        live = session.execute(
            sa.text(
                "SELECT count(*) FROM auth_sessions s JOIN users u ON u.id = s.user_id "
                "WHERE u.email = :email AND s.revoked_at IS NULL"
            ),
            {"email": EMAIL},
        ).scalar()
    assert live == 0


def test_the_reset_is_audited_as_a_password_change(
    client: TestClient, outbox: Recorder, engine: Engine
) -> None:
    token = ask_for_link(client, outbox)
    client.post(CONFIRM, json={"token": token, "new_password": NEW_PASSWORD})

    with sessionmaker(bind=engine, future=True)() as session:
        actions = session.execute(
            sa.text(
                "SELECT a.action FROM audit_events a JOIN users u ON u.id = a.actor_user_id "
                "WHERE u.email = :email"
            ),
            {"email": EMAIL},
        ).scalars()
        recorded = list(actions)
    assert recorded == ["auth.password_changed"]


# --- rate limit -------------------------------------------------------------------------------


def test_asking_is_rate_limited_per_client(client: TestClient) -> None:
    answers = [
        client.post(RESET, json={"email": f"n{i}@example.test"}).status_code for i in range(6)
    ]

    assert answers == [202] * 5 + [429]
