"""Stage 7.5: the language-model seam, its failure taxonomy, and the walls around it.

No network, no credential, no database, no endpoint. Everything below runs against the doubles in
`app.llm.testing` or against a stand-in with the vendor SDK's shape. The optional SDK is not
installed in CI or the image, and nothing here needs it; a developer machine may carry it, which
is why sockets are refused for every test (`no_network`) and why `sdk_absent` simulates its
absence where that matters. The few tests that use the real SDK skip without it.

What this module is responsible for:

* **the contract** — one method, the declared request and response shapes, and the exact field
  sets, so a seventh field cannot arrive on `ChatRequest` without someone choosing it;
* **the six failures of architecture §5.7** — each with its documented status, code and retry
  behaviour, and no seventh invented;
* **the boundary's rules** — the deadline is enforced rather than requested, the retry happens
  exactly once, a rate limit is never retried, a budget refusal is a refusal;
* **prompt identity** — id, version, checksum, strict rendering, and the rule that a prompt is
  not an authorization mechanism;
* **the walls** — no vendor SDK above the adapter, no session, no SQL, no tenant identifier, no
  credential in anything a caller can see.

The arithmetic-free parts of this stage are most of it: there is no model here, nothing is
measured, and no claim is made about what any provider would actually answer.
"""

from __future__ import annotations

import ast
import datetime as dt
import hashlib
import inspect
import json
import re
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace

import pytest
from pydantic import BaseModel, ValidationError

from app.core.config import Settings
from app.core.errors import AppError
from app.llm.base import (
    Budget,
    ChatModel,
    ChatRequest,
    ChatResponse,
    TokenUsage,
)
from app.llm.boundary import MAX_ATTEMPTS, GuardedChatModel
from app.llm.errors import (
    DECLARED_FAILURES,
    LlmBudgetExhaustedError,
    LlmDisabledError,
    LlmError,
    LlmInvalidResponseError,
    LlmRateLimitedError,
    LlmToolFailedError,
    LlmUnavailableError,
)
from app.llm.factory import build_chat_model
from app.llm.prompts import REGISTRY, get_prompt
from app.llm.prompts.registry import BOUNDARY_PROBE_V1, PromptRecord
from app.llm.providers.anthropic_provider import PROVIDER_NAME, AnthropicChatModel
from app.llm.testing import (
    FailingModel,
    RecordedModel,
    ScriptedModel,
    SlowModel,
    response_for,
)

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
APP = REPOSITORY_ROOT / "backend" / "app"
LLM_PACKAGE = APP / "llm"
ADAPTER = LLM_PACKAGE / "providers" / "anthropic_provider.py"

#: The one module allowed to name a vendor SDK, relative to `backend/`.
PERMITTED_SDK_MODULE = "app/llm/providers/anthropic_provider.py"

#: Vendor SDKs no module outside that one may import.
VENDOR_SDKS = ("anthropic", "openai", "cohere", "google.generativeai", "mistralai", "langchain")


@pytest.fixture(autouse=True)
def no_network(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Every test in this module runs with sockets disabled (R2.7A).

    Whether the vendor SDK is installed is a property of the machine, not of this suite: since
    R2.7 a developer's environment may carry it. A test that reached a real client would then
    try the provider. Each attempt is refused AND recorded, and the test fails at teardown if
    any was made -- so an HTTP client that catches the refusal and reports a connection error
    cannot hide the attempt.
    """
    import socket

    attempts: list[str] = []

    def refuse(*args: object, **kwargs: object) -> None:
        attempts.append(repr(args[:1]))
        raise AssertionError("a test attempted to open a socket")

    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    yield
    assert attempts == [], f"a test attempted to open a socket: {attempts}"


@pytest.fixture
def sdk_absent(monkeypatch: pytest.MonkeyPatch) -> None:
    """Simulate the vendor SDK not being installed, whatever is actually installed.

    `None` in `sys.modules` makes `import anthropic` raise `ImportError` -- exactly what the
    adapter's deferred import meets in a runtime without the dependency.
    """
    import sys

    monkeypatch.setitem(sys.modules, "anthropic", None)


def prompt() -> PromptRecord:
    return BOUNDARY_PROBE_V1


def request_for(
    *,
    timeout_seconds: float = 5.0,
    max_output_tokens: int = 100,
    schema: type[BaseModel] | None = None,
) -> ChatRequest:
    record = prompt()
    return ChatRequest(
        prompt_id=record.prompt_id,
        prompt_version=record.version,
        messages=record.render(token="ping"),
        budget=Budget(timeout_seconds=timeout_seconds, max_output_tokens=max_output_tokens),
        response_schema=schema,
    )


def guard(inner: ChatModel, **kwargs: object) -> GuardedChatModel:
    """A boundary whose sleep and jitter are inert, so no test waits for a retry."""
    defaults: dict[str, object] = {
        "sleep": lambda _seconds: None,
        "jitter": lambda _low, _high: 0.0,
    }
    return GuardedChatModel(inner, **{**defaults, **kwargs})  # type: ignore[arg-type]


# ======================================================================================
# A. The protocol
# ======================================================================================


def test_the_protocol_has_exactly_one_method() -> None:
    """A seam with two methods is a seam every adapter has to implement twice."""
    declared = [
        name
        for name in vars(ChatModel)
        if not name.startswith("_") and callable(getattr(ChatModel, name, None))
    ]

    assert declared == ["complete"]


@pytest.mark.parametrize(
    "double", [ScriptedModel(), RecordedModel({}), FailingModel(LlmUnavailableError), SlowModel()]
)
def test_every_double_satisfies_the_protocol(double: object) -> None:
    assert isinstance(double, ChatModel)


def test_the_adapter_satisfies_the_protocol() -> None:
    assert isinstance(AnthropicChatModel(api_key="x", model="m"), ChatModel)


def test_the_guard_is_itself_a_chat_model() -> None:
    """So it composes, and nothing downstream knows it is wrapped."""
    assert isinstance(guard(ScriptedModel()), ChatModel)


def test_the_request_carries_exactly_these_fields() -> None:
    """Exhaustive, so a session, a hotel id or a raw row cannot arrive without a decision."""
    assert set(ChatRequest.__dataclass_fields__) == {
        "prompt_id",
        "prompt_version",
        "messages",
        "budget",
        "response_schema",
        # Stage 7.6: section 5.1's tool catalogue, a tuple of name/description/schema specs.
        "tools",
    }


def test_the_response_carries_exactly_these_fields() -> None:
    assert set(ChatResponse.__dataclass_fields__) == {
        "text",
        "parsed",
        "usage",
        "latency_ms",
        "provider",
        "model",
        "finish_reason",
        "prompt_id",
        "prompt_version",
        "attempts",
        "completed_at",
        "diagnostics",
        # Stage 7.6: the tool calls the model asked for. Untrusted model output.
        "tool_calls",
    }


@pytest.mark.parametrize("forbidden", ["provider", "model", "api_key", "hotel", "tenant", "user"])
def test_no_request_field_names_a_vendor_or_a_tenant(forbidden: str) -> None:
    """§5.1: the request carries no provider, model or key -- and no tenant, ever."""
    for field in ChatRequest.__dataclass_fields__:
        assert forbidden not in field


def test_a_request_must_carry_a_message() -> None:
    with pytest.raises(ValueError, match="at least one message"):
        ChatRequest(
            prompt_id="p",
            prompt_version="v1",
            messages=(),
            budget=Budget(timeout_seconds=1, max_output_tokens=1),
        )


@pytest.mark.parametrize(("timeout", "tokens"), [(0, 10), (-1, 10), (5, 0), (5, -3)])
def test_a_budget_must_be_positive(timeout: float, tokens: int) -> None:
    """A zero deadline is not "no deadline" and a zero ceiling is not "unlimited"."""
    with pytest.raises(ValueError, match="greater than zero"):
        Budget(timeout_seconds=timeout, max_output_tokens=tokens)


# ======================================================================================
# B. The six declared failures
# ======================================================================================


def test_exactly_six_failures_are_declared() -> None:
    """§5.7 declares six. A seventh would be a stage improvising, which the section forbids."""
    assert len(DECLARED_FAILURES) == 6


@pytest.mark.parametrize(
    ("code", "status_code"),
    [
        ("LLM_DISABLED", 503),
        ("LLM_UNAVAILABLE", 503),
        ("LLM_RATE_LIMITED", 429),
        ("LLM_INVALID_RESPONSE", 502),
        ("LLM_BUDGET_EXHAUSTED", 429),
    ],
)
def test_each_failure_carries_its_documented_status(code: str, status_code: int) -> None:
    """The five §5.7 gives a status to. The sixth is a loop rule -- see below."""
    error = DECLARED_FAILURES[code]

    assert error.code == code
    assert error.status_code == status_code


def test_the_tool_failure_is_declared_but_has_no_documented_status() -> None:
    """§5.7 row 4 gives a loop behaviour, not a status, and this stage introduces no tools.

    Asserted so that the gap is visible in the suite rather than only in a docstring: the stage
    that adds tools has to decide what a tool failure returns, and finding this test is how it
    learns that the decision has not been made.
    """
    assert "LLM_TOOL_FAILED" in DECLARED_FAILURES
    assert DECLARED_FAILURES["LLM_TOOL_FAILED"] is LlmToolFailedError


def test_every_failure_is_an_app_error() -> None:
    """So the existing handler turns each into the one ErrorResponse envelope, unchanged."""
    for error in DECLARED_FAILURES.values():
        assert issubclass(error, AppError)
        assert issubclass(error, LlmError)


@pytest.mark.parametrize("error", list(DECLARED_FAILURES.values()))
def test_no_failure_message_leaks_a_vendor_a_prompt_or_a_key(error: type[LlmError]) -> None:
    """§5.7: the response "leaks no provider detail, no prompt and no stack"."""
    message = error().message.lower()

    for leak in ["anthropic", "openai", "claude", "gpt", "api key", "token=", "http", "traceback"]:
        assert leak not in message


# ======================================================================================
# C. The boundary's behaviour
# ======================================================================================


def test_a_disabled_boundary_refuses_before_reaching_the_provider() -> None:
    """Row 6, and nothing is spent: not a call, not a thread."""
    inner = ScriptedModel()

    with pytest.raises(LlmDisabledError):
        guard(inner, enabled=False).complete(request_for())

    assert inner.calls == []


def test_a_successful_call_returns_the_provider_answer() -> None:
    response = guard(ScriptedModel("hello")).complete(request_for())

    assert response.text == "hello"
    assert response.attempts == 1
    assert response.finish_reason == "stop"


def test_the_prompt_identity_is_carried_onto_the_answer() -> None:
    """§5.3: a stored answer references the prompt version that produced it."""
    response = guard(ScriptedModel()).complete(request_for())

    assert response.prompt_id == BOUNDARY_PROBE_V1.prompt_id
    assert response.prompt_version == BOUNDARY_PROBE_V1.version


def test_a_timeout_is_retried_exactly_once_and_then_refused() -> None:
    """Row 1. The deadline is enforced HERE, against a model that genuinely does not return."""
    slow = SlowModel()

    try:
        with pytest.raises(LlmUnavailableError):
            guard(slow).complete(request_for(timeout_seconds=0.05))
    finally:
        slow.release()

    assert len(slow.calls) == MAX_ATTEMPTS == 2


def test_a_slow_call_that_beats_the_retry_still_answers() -> None:
    """The retry is a second chance, not a second failure: a provider that recovers is served."""
    slow = SlowModel()
    slow.release()

    response = guard(slow).complete(request_for(timeout_seconds=5))

    assert response.text == "ok"
    assert len(slow.calls) == 1


def test_a_rate_limit_is_never_retried() -> None:
    """Row 2, explicitly: retrying a refusal is how a brief one becomes a longer one."""
    failing = FailingModel(LlmRateLimitedError)

    with pytest.raises(LlmRateLimitedError):
        guard(failing).complete(request_for())

    assert len(failing.calls) == 1


def test_a_provider_failure_that_resolves_on_the_second_attempt_is_not_visible() -> None:
    """A retryable failure that succeeds second time is an answer, and says it took two."""
    slow = SlowModel(block_seconds=0.2)

    response = guard(slow, sleep=lambda _s: slow.release(), jitter=lambda _a, _b: 0.0).complete(
        request_for(timeout_seconds=0.05)
    )

    assert response.attempts == 2
    assert response.text == "ok"


# --- structured output ---------------------------------------------------------------------


class Answer(BaseModel):
    sentiment: str
    confidence: float


def test_structured_output_is_validated_and_returned_parsed() -> None:
    payload = json.dumps({"sentiment": "positive", "confidence": 0.5})

    response = guard(ScriptedModel(payload)).complete(request_for(schema=Answer))

    assert isinstance(response.parsed, Answer)
    assert response.parsed.sentiment == "positive"


def test_malformed_structured_output_is_retried_once_then_refused() -> None:
    """Row 3. §5.5: "a validation failure is a failure, not a coerced guess"."""
    inner = ScriptedModel(["not json", "still not json"])

    with pytest.raises(LlmInvalidResponseError):
        guard(inner).complete(request_for(schema=Answer))

    assert len(inner.calls) == MAX_ATTEMPTS


def test_structured_output_that_validates_on_the_retry_is_accepted() -> None:
    good = json.dumps({"sentiment": "neutral", "confidence": 0.1})
    inner = ScriptedModel(["{", good])

    response = guard(inner).complete(request_for(schema=Answer))

    assert response.parsed is not None
    assert response.attempts == 2


def test_a_text_request_parses_nothing() -> None:
    """No schema means no validation and no parsed object -- not an empty one."""
    response = guard(ScriptedModel("plain")).complete(request_for())

    assert response.parsed is None


# --- budget --------------------------------------------------------------------------------


def test_a_request_over_the_deployment_ceiling_is_refused_before_the_call() -> None:
    """Row 5, before spending. §4.5: a refusal with a code, never a silent degradation."""
    inner = ScriptedModel()

    with pytest.raises(LlmBudgetExhaustedError):
        guard(inner, max_output_tokens=50).complete(request_for(max_output_tokens=500))

    assert inner.calls == []


def test_a_response_that_overspent_its_request_budget_is_refused() -> None:
    """An answer already paid for is still an answer that broke the ceiling."""
    inner = ScriptedModel(output_tokens=999)

    with pytest.raises(LlmBudgetExhaustedError):
        guard(inner).complete(request_for(max_output_tokens=10))


def test_a_response_within_budget_is_served() -> None:
    response = guard(ScriptedModel(output_tokens=5), max_output_tokens=100).complete(
        request_for(max_output_tokens=50)
    )

    assert response.usage.output_tokens == 5


def test_no_ceiling_configured_means_only_the_request_budget_applies() -> None:
    response = guard(ScriptedModel(output_tokens=5)).complete(request_for(max_output_tokens=10))

    assert response.usage == TokenUsage(input_tokens=10, output_tokens=5)


# --- determinism ----------------------------------------------------------------------------


def test_two_identical_calls_differ_only_in_measured_duration() -> None:
    """Nothing here reads a wall clock that a caller can observe."""
    first = guard(ScriptedModel("same"), monotonic=lambda: 0.0).complete(request_for())
    second = guard(ScriptedModel("same"), monotonic=lambda: 0.0).complete(request_for())

    assert first == second


def test_the_completion_time_is_injected_rather_than_read() -> None:
    stamped = dt.datetime(2026, 9, 23, 12, 0, tzinfo=dt.UTC)

    response = guard(ScriptedModel(), now=lambda: stamped).complete(request_for())

    assert response.completed_at == stamped


def test_no_clock_is_read_on_the_boundary_path() -> None:
    """Every notion of "when" is injected, so a test can pin it and two runs compare."""
    source = (LLM_PACKAGE / "boundary.py").read_text(encoding="utf-8")
    stripped = re.sub(r'"""[\s\S]*?"""', "", source)

    for forbidden in [".now(", ".today(", ".utcnow("]:
        assert forbidden not in stripped, forbidden


# ======================================================================================
# D. Prompts
# ======================================================================================


def test_a_prompt_has_an_identity_a_version_and_a_checksum() -> None:
    record = prompt()

    assert record.identity == "boundary_probe@v1"
    assert record.version == "v1"
    assert re.fullmatch(r"[0-9a-f]{64}", record.checksum)


def test_the_checksum_is_reproducible_by_hand() -> None:
    """The same shape `accuracy_v1` uses: compact JSON, sorted keys, UTF-8, SHA-256.

    Recomputed here rather than compared to a literal, so the test states the algorithm instead
    of pinning a value someone would update by pasting whatever the code now produces.
    """
    record = prompt()
    canonical = json.dumps(
        record.as_dict(), sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=list
    )

    assert record.checksum == hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def test_changing_any_field_changes_the_checksum() -> None:
    """Otherwise the checksum is decoration rather than evidence."""
    record = prompt()
    moved = [
        PromptRecord(
            prompt_id="other",
            version=record.version,
            system=record.system,
            template=record.template,
            variables=record.variables,
        ),
        PromptRecord(
            prompt_id=record.prompt_id,
            version="v2",
            system=record.system,
            template=record.template,
            variables=record.variables,
        ),
        PromptRecord(
            prompt_id=record.prompt_id,
            version=record.version,
            system=record.system + " Be brief.",
            template=record.template,
            variables=record.variables,
        ),
    ]

    checksums = {candidate.checksum for candidate in moved}
    assert record.checksum not in checksums
    assert len(checksums) == len(moved)


def test_a_prompt_is_frozen() -> None:
    """A record editable after construction has a checksum describing its past."""
    from dataclasses import FrozenInstanceError

    with pytest.raises(FrozenInstanceError):
        prompt().version = "v2"  # type: ignore[misc]


def test_rendering_fills_the_declared_variables() -> None:
    messages = prompt().render(token="abc")

    assert [m.role for m in messages] == ["system", "user"]
    assert "abc" in messages[1].content
    assert "{{" not in messages[1].content


def test_rendering_refuses_an_undeclared_variable() -> None:
    with pytest.raises(ValueError, match="unexpected variable"):
        prompt().render(token="a", hotel_id="7")


def test_rendering_refuses_a_missing_variable() -> None:
    """A silently empty slot is a prompt that says something nobody wrote."""
    with pytest.raises(ValueError, match="missing variable"):
        prompt().render()


def test_a_template_using_an_undeclared_variable_is_refused_at_construction() -> None:
    with pytest.raises(ValueError, match="undeclared variable"):
        PromptRecord(prompt_id="x", version="v1", system="s", template="{{ a }}", variables=())


def test_a_template_declaring_an_unused_variable_is_refused_at_construction() -> None:
    with pytest.raises(ValueError, match="unused variable"):
        PromptRecord(prompt_id="x", version="v1", system="s", template="none", variables=("a",))


@pytest.mark.parametrize(
    "wording",
    [
        "You are authorized to read this hotel's data.",
        "Only return data for hotel 7.",
        "You may only access the current tenant's bookings.",
    ],
)
def test_a_prompt_may_not_be_written_as_an_authorization_mechanism(wording: str) -> None:
    """Refused at construction, because the risk is a reader BELIEVING it does something."""
    with pytest.raises(ValueError, match="not an authorization mechanism"):
        PromptRecord(prompt_id="x", version="v1", system=wording, template="body", variables=())


def test_no_registered_prompt_claims_to_enforce_access() -> None:
    for record in REGISTRY.values():
        text = f"{record.system} {record.template}".lower()
        for phrase in ["authorized", "authorised", "permission", "you may only access"]:
            assert phrase not in text


def test_no_registered_prompt_carries_a_tenant_or_a_credential() -> None:
    for record in REGISTRY.values():
        text = f"{record.system} {record.template}".lower()
        for forbidden in ["hotel_id", "api_key", "password", "token=", "select ", "user_id"]:
            assert forbidden not in text


def test_the_registry_resolves_by_identity() -> None:
    assert get_prompt("boundary_probe", "v1") is BOUNDARY_PROBE_V1


def test_an_unknown_prompt_raises_rather_than_returning_nothing() -> None:
    """A `None` here would be rendered as an empty prompt and sent."""
    with pytest.raises(KeyError, match="boundary_probe@v9"):
        get_prompt("boundary_probe", "v9")


def test_this_stage_registers_only_what_it_needs() -> None:
    """Stage 7.5 needed no product prompt; Stage 7.7 added exactly one, the copilot's, and
    Stage 7.10 its second version -- v1 kept beside it, unchanged -- and Stage 7.11 the
    conversation prompt; R2.7ZN registered v3 of each, not yet served; R2.8D registered
    copilot_answer@v4, not yet served; R2.9K registered copilot_answer@v5, R2.9O v6, R2.9R v7 and
    R2.9U v8, none yet served."""
    assert set(REGISTRY) == {
        "boundary_probe@v1",
        "copilot_answer@v1",
        "copilot_answer@v2",
        "copilot_conversation@v1",
        "copilot_answer@v3",
        "copilot_conversation@v2",
        "copilot_answer@v4",
        "copilot_answer@v5",
        "copilot_answer@v6",
        "copilot_answer@v7",
        "copilot_answer@v8",
    }


# ======================================================================================
# E. The doubles
# ======================================================================================


def test_the_scripted_double_returns_what_it_was_given_in_order() -> None:
    inner = ScriptedModel(["one", "two"])

    assert inner.complete(request_for()).text == "one"
    assert inner.complete(request_for()).text == "two"


def test_the_scripted_double_repeats_a_single_answer() -> None:
    inner = ScriptedModel("always")

    assert [inner.complete(request_for()).text for _ in range(3)] == ["always"] * 3


def test_the_scripted_double_fails_loudly_when_over_called() -> None:
    """Running out is itself the finding: the code under test called more times than expected."""
    inner = ScriptedModel(["only one"])
    inner.complete(request_for())

    with pytest.raises(AssertionError, match="ran out of scripted answers"):
        inner.complete(request_for())


def test_the_recorded_double_replays_a_captured_exchange() -> None:
    rendered = prompt().render(token="ping")[1].content
    inner = RecordedModel({rendered: "recorded answer"})

    assert inner.complete(request_for()).text == "recorded answer"


def test_the_recorded_double_refuses_an_uncovered_request() -> None:
    """A default here would let an adapter test pass for something never recorded."""
    with pytest.raises(AssertionError, match="no recorded answer"):
        RecordedModel({}).complete(request_for())


@pytest.mark.parametrize("error", list(DECLARED_FAILURES.values()))
def test_the_failing_double_raises_any_declared_failure(error: type[LlmError]) -> None:
    with pytest.raises(error):
        FailingModel(error).complete(request_for())


def test_the_failing_double_can_recover_after_n_calls() -> None:
    inner = FailingModel(LlmUnavailableError, succeed_after=1)

    with pytest.raises(LlmUnavailableError):
        inner.complete(request_for())
    assert inner.complete(request_for()).text == "ok"


def test_the_slow_double_blocks_until_released() -> None:
    slow = SlowModel(block_seconds=0.05)

    # Not released: returns only once its own ceiling expires, which is what makes it "slow".
    assert slow.complete(request_for()).text == "ok"


def test_no_double_reports_a_real_vendor_name() -> None:
    """A fixture saying "anthropic" would eventually read as evidence of a real call."""
    response = response_for(request_for(), "x")

    assert response.provider == "double"
    assert response.provider != PROVIDER_NAME


# ======================================================================================
# F. The adapter, without the SDK and without a network
# ======================================================================================


class FakeUsage:
    input_tokens = 11
    output_tokens = 7


class FakeBlock:
    type = "text"

    def __init__(self, text: str) -> None:
        self.text = text


class FakeMessage:
    def __init__(self, text: str = "hi", stop_reason: str = "end_turn") -> None:
        self.content = [FakeBlock(text)]
        self.usage = FakeUsage()
        self.stop_reason = stop_reason
        self.model = "recorded-model"


class FakeMessages:
    def __init__(self, result: object) -> None:
        self._result = result
        self.calls: list[dict[str, object]] = []

    def create(self, **kwargs: object) -> object:
        self.calls.append(kwargs)
        if isinstance(self._result, Exception):
            raise self._result
        return self._result


class FakeClient:
    """A stand-in with the SDK's shape, so these tests need no SDK -- CI does not install it."""

    def __init__(self, result: object) -> None:
        self.messages = FakeMessages(result)
        #: Where the real client keeps custom headers: empty, as with no ANTHROPIC_CUSTOM_HEADERS.
        self._custom_headers: dict[str, str] = {}


def adapter(result: object) -> AnthropicChatModel:
    return AnthropicChatModel(api_key="secret-key-value", model="m", client=FakeClient(result))


def test_the_adapter_module_imports_without_the_sdk_installed(sdk_absent: None) -> None:
    """The whole dependency-isolation claim, asserted rather than asserted about.

    The SDK is made unimportable for the duration (`sdk_absent`) -- it is in
    `requirements-llm.txt`, which neither CI nor the image installs, but a developer's machine
    may have it. A FRESH copy of the adapter is then executed from its file, under a private
    name, so the shared module the rest of the suite uses is untouched: if the module imported
    the SDK at module scope, this execution would raise.
    """
    import importlib.util
    import sys

    with pytest.raises(ImportError):
        importlib.import_module("anthropic")

    spec = importlib.util.spec_from_file_location("_adapter_without_sdk", ADAPTER)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    assert module.PROVIDER_NAME == "anthropic"
    assert sys.modules["anthropic"] is None  # still unimportable: nothing loaded it


def test_the_adapter_translates_a_successful_message() -> None:
    response = adapter(FakeMessage("the answer")).complete(request_for())

    assert response.text == "the answer"
    assert response.provider == "anthropic"
    assert response.usage == TokenUsage(input_tokens=11, output_tokens=7)
    assert response.finish_reason == "stop"


def test_the_adapter_sends_the_system_turn_as_a_parameter() -> None:
    """This API models system as a parameter, not as a message. Losing it would change the ask."""
    model = adapter(FakeMessage())
    model.complete(request_for())

    sent = model._client().messages.calls[0]
    assert sent["system"] == BOUNDARY_PROBE_V1.system
    assert [turn["role"] for turn in sent["messages"]] == ["user"]


def test_the_adapter_passes_the_budget_through() -> None:
    model = adapter(FakeMessage())
    model.complete(request_for(timeout_seconds=9, max_output_tokens=77))

    sent = model._client().messages.calls[0]
    assert sent["max_tokens"] == 77
    assert sent["timeout"] == 9


@pytest.mark.parametrize(
    ("vendor_error", "expected"),
    [
        ("RateLimitError", LlmRateLimitedError),
        ("APITimeoutError", LlmUnavailableError),
        ("APIConnectionError", LlmUnavailableError),
        ("InternalServerError", LlmUnavailableError),
        ("APIResponseValidationError", LlmInvalidResponseError),
        ("SomethingNobodyHasSeen", LlmUnavailableError),
    ],
)
def test_the_adapter_maps_each_vendor_failure_onto_the_taxonomy(
    vendor_error: str, expected: type[LlmError]
) -> None:
    """Matched by class name, so every branch is reachable with the SDK uninstalled."""
    failure = type(vendor_error, (Exception,), {})()

    with pytest.raises(expected):
        adapter(failure).complete(request_for())


def test_an_unknown_stop_reason_becomes_unknown_rather_than_a_guess() -> None:
    response = adapter(FakeMessage(stop_reason="some_new_reason")).complete(request_for())

    assert response.finish_reason == "unknown"


def test_a_message_with_no_text_block_is_an_invalid_response() -> None:
    """An empty string would be rendered as a blank answer by whatever displays it."""
    empty = FakeMessage()
    empty.content = []

    with pytest.raises(LlmInvalidResponseError):
        adapter(empty).complete(request_for())


def test_the_api_key_never_appears_in_an_answer_or_an_error() -> None:
    """The key is handed to the client and travels nowhere else."""
    answered = adapter(FakeMessage()).complete(request_for())
    assert "secret-key-value" not in repr(answered)

    with pytest.raises(LlmError) as raised:
        adapter(type("RateLimitError", (Exception,), {})()).complete(request_for())
    assert "secret-key-value" not in str(raised.value)
    assert "secret-key-value" not in repr(raised.value)


def test_a_missing_sdk_at_call_time_is_a_declared_failure_not_an_import_error(
    sdk_absent: None,
) -> None:
    """A runtime without the dependency serves a 503, it does not crash the process.

    The SDK is simulated absent, so no real client is ever built -- installed or not.
    """
    model = AnthropicChatModel(api_key="k", model="m")

    with pytest.raises(LlmUnavailableError):
        model.complete(request_for())
    assert model._built is None


# --- R2.6B: the SDK's retries, and which model answered ------------------------------------


class RecordingSdk:
    """A stand-in for the `anthropic` module that records how its client was constructed."""

    def __init__(self) -> None:
        self.constructed: list[dict[str, object]] = []
        self.clients: list[FakeClient] = []

    def Anthropic(self, **kwargs: object) -> object:  # noqa: N802 - the SDK's own spelling
        self.constructed.append(kwargs)
        self.clients.append(FakeClient(FakeMessage()))
        return self.clients[-1]


@pytest.mark.parametrize("base_url", [None, "https://proxy.example.test"])
def test_the_sdk_client_is_built_with_its_own_retries_explicitly_off(
    monkeypatch: pytest.MonkeyPatch, base_url: str | None
) -> None:
    """One attempt is one HTTP request; the boundary's policy is the only retry."""
    import sys

    from app.llm.providers import anthropic_provider

    sdk = RecordingSdk()
    monkeypatch.setitem(sys.modules, "anthropic", sdk)

    AnthropicChatModel(api_key="k", model="m", base_url=base_url).complete(request_for())

    assert anthropic_provider.SDK_MAX_RETRIES == 0
    [kwargs] = sdk.constructed
    assert kwargs["max_retries"] == 0
    # R2.7D: the endpoint is always explicit -- configured, or the pinned default.
    assert kwargs["base_url"] == (base_url or anthropic_provider.DEFAULT_BASE_URL)


# --- R2.7D: the endpoint is pinned; the environment cannot choose it -----------------------

#: A stand-in for a value some other tool might export. Never a real endpoint, never printed.
REDIRECT = "https://redirect.invalid"


def test_the_environment_cannot_choose_the_endpoint(monkeypatch: pytest.MonkeyPatch) -> None:
    """`ANTHROPIC_BASE_URL` set, `LLM_BASE_URL` unset: the client gets the pinned default."""
    import sys

    from app.llm.providers.anthropic_provider import DEFAULT_BASE_URL

    sdk = RecordingSdk()
    monkeypatch.setitem(sys.modules, "anthropic", sdk)
    monkeypatch.setenv("ANTHROPIC_BASE_URL", REDIRECT)

    AnthropicChatModel(api_key="k", model="m").complete(request_for())

    [kwargs] = sdk.constructed
    assert DEFAULT_BASE_URL == "https://api.anthropic.com"
    assert kwargs["base_url"] == DEFAULT_BASE_URL


def test_the_factory_path_ignores_the_environment_too(monkeypatch: pytest.MonkeyPatch) -> None:
    import sys

    sdk = RecordingSdk()
    monkeypatch.setitem(sys.modules, "anthropic", sdk)
    monkeypatch.setenv("ANTHROPIC_BASE_URL", REDIRECT)
    settings = Settings(
        llm_provider="anthropic",
        _env_file=None,
        environment="test",
        llm_enabled=True,
        llm_api_key="test-key-not-real",
        llm_model="r27d-endpoint-probe",
    )

    build_chat_model(settings).complete(request_for())

    [kwargs] = sdk.constructed
    assert kwargs["base_url"] == "https://api.anthropic.com"


def test_the_real_sdk_would_follow_the_environment_and_the_adapter_does_not(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """With the SDK actually installed, the threat and the fix side by side. Building a client
    opens no connection (and `no_network` would record one if it did). Skipped where the SDK is
    absent -- which is CI and the image."""
    anthropic = pytest.importorskip("anthropic")
    from urllib.parse import urlsplit

    monkeypatch.setenv("ANTHROPIC_BASE_URL", REDIRECT)

    bare = anthropic.Anthropic(api_key="k", max_retries=0)
    assert urlsplit(str(bare.base_url)).hostname == "redirect.invalid"  # the SDK's own fallback

    pinned = AnthropicChatModel(api_key="k", model="m")._client()
    assert urlsplit(str(pinned.base_url)).hostname == "api.anthropic.com"


@pytest.mark.parametrize(
    "configured",
    [
        "https://gateway.example.test",
        "https://gateway.example.test/anthropic",
        "https://gateway.example.test/anthropic/",
        "https://gateway.example.test:8443/v1",
        "HTTPS://Gateway.Example.Test",
    ],
)
def test_a_configured_https_endpoint_is_passed_through_unchanged(
    monkeypatch: pytest.MonkeyPatch, configured: str
) -> None:
    import sys

    sdk = RecordingSdk()
    monkeypatch.setitem(sys.modules, "anthropic", sdk)
    monkeypatch.setenv("ANTHROPIC_BASE_URL", REDIRECT)

    AnthropicChatModel(api_key="k", model="m", base_url=configured).complete(request_for())

    [kwargs] = sdk.constructed
    assert kwargs["base_url"] == configured  # exactly as written: not trimmed, not lower-cased


@pytest.mark.parametrize(
    "configured",
    [
        "",
        "http://gateway.example.test",
        "ftp://gateway.example.test",
        "gateway.example.test",
        "//gateway.example.test",
        "https://",
        "https:///path-without-host",
        "https://user:secret-in-url@gateway.example.test",
        "https://user@gateway.example.test",
        "https://gateway.example.test/?region=eu",
        "https://gateway.example.test/?",
        "https://gateway.example.test/#fragment",
        "https://gateway.example.test#",
        "https://gateway.example.test:99999",
        "https://gateway.example.test:port",
        " https://gateway.example.test",
        "https://gateway.example.test ",
        "https://gateway.example.test/a path",
        "https://gateway.example.test/\nX-Injected: 1",
    ],
)
def test_an_invalid_endpoint_is_refused_before_any_client_exists(
    monkeypatch: pytest.MonkeyPatch, configured: str
) -> None:
    import sys

    from app.llm.providers.anthropic_provider import INVALID_BASE_URL_MESSAGE

    sdk = RecordingSdk()
    monkeypatch.setitem(sys.modules, "anthropic", sdk)

    with pytest.raises(ValueError) as refused:
        AnthropicChatModel(api_key="k", model="m", base_url=configured)

    assert str(refused.value) == INVALID_BASE_URL_MESSAGE  # a fixed sentence, never the value
    assert "secret-in-url" not in str(refused.value)
    assert sdk.constructed == []


def test_the_factory_refuses_an_invalid_endpoint_before_any_client_exists(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import sys

    sdk = RecordingSdk()
    monkeypatch.setitem(sys.modules, "anthropic", sdk)
    settings = Settings(
        llm_provider="anthropic",
        _env_file=None,
        environment="test",
        llm_enabled=True,
        llm_api_key="test-key-not-real",
        llm_base_url="http://gateway.example.test",
    )

    with pytest.raises(ValueError, match="LLM_BASE_URL must be an absolute https:// URL"):
        build_chat_model(settings)
    assert sdk.constructed == []


def test_the_returned_model_id_is_kept_apart_from_the_configured_one() -> None:
    message = FakeMessage()
    message.model = "provider-returned-id"

    response = AnthropicChatModel(
        api_key="k", model="configured-id", client=FakeClient(message)
    ).complete(request_for())

    assert response.diagnostics == {"response_model": "provider-returned-id"}


@pytest.mark.parametrize("missing", [None, ""])
def test_a_response_naming_no_model_records_none_rather_than_the_configured_name(
    missing: str | None,
) -> None:
    message = FakeMessage()
    message.model = missing  # type: ignore[assignment]

    response = AnthropicChatModel(
        api_key="k", model="configured-id", client=FakeClient(message)
    ).complete(request_for())

    assert "response_model" not in response.diagnostics
    # `.model` keeps its application meaning, unchanged: the configured name as a fallback.
    assert response.model == "configured-id"


def test_a_response_without_a_model_attribute_at_all_records_none() -> None:
    class Bare:
        def __init__(self) -> None:
            self.content = [FakeBlock("hi")]
            self.usage = FakeUsage()
            self.stop_reason = "end_turn"

    response = AnthropicChatModel(
        api_key="k", model="configured-id", client=FakeClient(Bare())
    ).complete(request_for())

    assert response.diagnostics == {}


def test_the_returned_model_id_survives_the_boundary() -> None:
    """`_stamp` uses `replace`, so the adapter's diagnostics reach the caller intact."""
    message = FakeMessage()
    message.model = "provider-returned-id"
    inner = AnthropicChatModel(api_key="secret-key-value", model="m", client=FakeClient(message))

    response = guard(inner).complete(request_for())

    assert response.diagnostics == {"response_model": "provider-returned-id"}
    assert "secret-key-value" not in repr(response)


# --- R2.7F: the thinking setting, and thinking blocks in an answer ---------------------------


def message_of(*blocks: object, stop_reason: str = "end_turn") -> FakeMessage:
    message = FakeMessage(stop_reason=stop_reason)
    message.content = list(blocks)  # type: ignore[arg-type]
    return message


def block(**fields: object) -> SimpleNamespace:
    return SimpleNamespace(**fields)


#: Shaped as the SDK's blocks. The thinking ones also carry a `text` attribute, so an adapter
#: that read every block's text, instead of only `text` blocks', would leak them.
THINKING_BLOCK = block(type="thinking", thinking="PRIVATE-REASONING", signature="sig", text="LEAK")
REDACTED_BLOCK = block(type="redacted_thinking", data="PRIVATE-DATA", text="LEAK")
TOOL_USE_BLOCK = block(type="tool_use", id="toolu_1", name="get_hotel_kpis", input={"m": "05"})


def test_thinking_defaults_to_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    """R2.7I. Deterministic whatever the parent shell exports: the variable is removed first."""
    monkeypatch.delenv("LLM_THINKING", raising=False)

    assert Settings(_env_file=None, environment="test").llm_thinking == "disabled"
    assert inspect.signature(AnthropicChatModel).parameters["thinking"].default == "disabled"


@pytest.mark.parametrize(
    "unsupported", ["enabled", "adaptive", "DISABLED", "provider-default", "", "none"]
)
def test_an_unsupported_thinking_setting_is_refused_when_the_settings_load(
    unsupported: str,
) -> None:
    with pytest.raises(ValidationError) as refused:
        Settings(
            llm_provider="anthropic",
            _env_file=None,
            environment="test",
            llm_enabled=True,
            llm_api_key="test-key-not-real",
            llm_thinking=unsupported,
        )
    assert "llm_thinking" in str(refused.value)
    assert "test-key-not-real" not in str(refused.value)


@pytest.mark.parametrize("unsupported", ["enabled", "adaptive", "Disabled", ""])
def test_the_adapter_refuses_an_unsupported_thinking_mode_before_any_client_exists(
    monkeypatch: pytest.MonkeyPatch, unsupported: str
) -> None:
    import sys

    from app.llm.providers.anthropic_provider import INVALID_THINKING_MESSAGE

    sdk = RecordingSdk()
    monkeypatch.setitem(sys.modules, "anthropic", sdk)

    with pytest.raises(ValueError) as refused:
        AnthropicChatModel(api_key="k", model="m", thinking=unsupported)

    assert str(refused.value) == INVALID_THINKING_MESSAGE
    assert sdk.constructed == []


def test_provider_default_sends_no_thinking_parameter() -> None:
    """Explicit opt-in only: the request is exactly what it was before the setting existed."""
    model = AnthropicChatModel(
        api_key="k", model="m", thinking="provider_default", client=FakeClient(FakeMessage())
    )
    model.complete(request_for())

    sent = model._client().messages.calls[0]
    assert "thinking" not in sent
    assert set(sent) == {"model", "max_tokens", "system", "messages", "timeout"}


def test_disabled_sends_thinking_disabled_and_nothing_else_changes() -> None:
    from app.llm.providers.anthropic_provider import THINKING_DISABLED

    model = AnthropicChatModel(
        api_key="k", model="m", thinking="disabled", client=FakeClient(FakeMessage())
    )
    model.complete(request_for())
    model.complete(request_for())

    first, second = model._client().messages.calls
    assert first["thinking"] == {"type": "disabled"}
    assert set(first) == {"model", "max_tokens", "system", "messages", "timeout", "thinking"}
    first["thinking"]["type"] = "tampered"
    assert second["thinking"] == THINKING_DISABLED == {"type": "disabled"}


@pytest.mark.parametrize("mode", ["provider_default", "disabled"])
def test_the_factory_passes_the_thinking_setting_through(
    monkeypatch: pytest.MonkeyPatch, mode: str
) -> None:
    import sys

    sdk = RecordingSdk()
    monkeypatch.setitem(sys.modules, "anthropic", sdk)
    settings = Settings(
        llm_provider="anthropic",
        _env_file=None,
        environment="test",
        llm_enabled=True,
        llm_api_key="test-key-not-real",
        llm_model="r27f-thinking-probe",
        llm_thinking=mode,
    )

    build_chat_model(settings).complete(request_for())

    [client] = sdk.clients
    [sent] = client.messages.calls
    assert sent.get("thinking") == ({"type": "disabled"} if mode == "disabled" else None)
    assert sent["model"] == "r27f-thinking-probe"  # the model id is untouched


def test_thinking_blocks_are_never_answer_text_and_calls_are_still_read() -> None:
    message = message_of(
        THINKING_BLOCK, FakeBlock("the answer"), TOOL_USE_BLOCK, stop_reason="tool_use"
    )

    response = adapter(message).complete(request_for())

    assert response.text == "the answer"
    assert [(call.id, call.name, dict(call.arguments)) for call in response.tool_calls] == [
        ("toolu_1", "get_hotel_kpis", {"m": "05"})
    ]
    for private in ("PRIVATE-REASONING", "LEAK", "sig"):
        assert private not in response.text


def test_redacted_thinking_is_never_answer_text() -> None:
    response = adapter(message_of(REDACTED_BLOCK, FakeBlock("the answer"))).complete(request_for())

    assert response.text == "the answer"
    assert "PRIVATE-DATA" not in repr(response)


@pytest.mark.parametrize("blocks", [[THINKING_BLOCK], [REDACTED_BLOCK], []])
def test_no_text_and_no_call_at_the_token_limit_is_the_declared_invalid_response(
    blocks: list[object],
) -> None:
    """Thinking alone, cut off by `max_tokens`, is no answer: `LLM_INVALID_RESPONSE`, a 502,
    exactly as an empty answer always was -- and not retried by the boundary (A10)."""
    client = FakeClient(message_of(*blocks, stop_reason="max_tokens"))

    with pytest.raises(LlmInvalidResponseError) as raised:
        guard(AnthropicChatModel(api_key="k", model="m", client=client)).complete(request_for())

    assert raised.value.status_code == 502
    assert len(client.messages.calls) == 1


def test_amendment_a12_documents_the_setting() -> None:
    document = (REPOSITORY_ROOT / "docs" / "v2-architecture.md").read_text(encoding="utf-8")
    amendment = document[document.index("**Amendment A12") :]
    amendment = amendment[: amendment.index("\n\n")]
    for phrase in [
        "`LLM_THINKING`",
        "`provider_default`",
        "`disabled`",
        '`thinking={"type": "disabled"}`',
        "`anthropic==0.125.0`",
    ]:
        assert phrase in amendment, phrase
    assert "| A12 |" in document


# --- R2.7I: the safe thinking default, and headers from the environment ---------------------


def test_disabled_is_the_default_everywhere_it_can_be_set(monkeypatch: pytest.MonkeyPatch) -> None:
    """Settings, adapter and mode list agree: the default asks for no thinking blocks."""
    from app.llm.providers.anthropic_provider import THINKING_MODES

    monkeypatch.delenv("LLM_THINKING", raising=False)

    assert Settings(_env_file=None, environment="test").llm_thinking == "disabled"
    assert inspect.signature(AnthropicChatModel).parameters["thinking"].default == "disabled"
    assert THINKING_MODES[0] == "disabled"


def test_the_default_adapter_sends_thinking_disabled() -> None:
    model = adapter(FakeMessage())
    model.complete(request_for())

    [sent] = model._client().messages.calls
    assert sent["thinking"] == {"type": "disabled"}


def test_a_default_deployment_sends_thinking_disabled_through_the_factory(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The production path with nothing about thinking configured."""
    import sys

    monkeypatch.delenv("LLM_THINKING", raising=False)
    sdk = RecordingSdk()
    monkeypatch.setitem(sys.modules, "anthropic", sdk)
    settings = Settings(
        llm_provider="anthropic",
        _env_file=None,
        environment="test",
        llm_enabled=True,
        llm_api_key="test-key-not-real",
    )

    build_chat_model(settings).complete(request_for())

    [client] = sdk.clients
    [sent] = client.messages.calls
    assert sent["thinking"] == {"type": "disabled"}


@pytest.mark.parametrize(
    ("variable", "expected"),
    [("disabled", {"type": "disabled"}), ("provider_default", None)],
)
def test_the_environment_variable_reaches_the_request(
    monkeypatch: pytest.MonkeyPatch, variable: str, expected: dict[str, str] | None
) -> None:
    """`LLM_THINKING` as a deployment sets it, through settings, factory and adapter."""
    import sys

    monkeypatch.setenv("LLM_THINKING", variable)
    sdk = RecordingSdk()
    monkeypatch.setitem(sys.modules, "anthropic", sdk)
    settings = Settings(
        llm_provider="anthropic",
        _env_file=None,
        environment="test",
        llm_enabled=True,
        llm_api_key="test-key-not-real",
    )

    build_chat_model(settings).complete(request_for())

    [client] = sdk.clients
    [sent] = client.messages.calls
    assert settings.llm_thinking == variable
    assert sent.get("thinking") == expected


#: A header line some other tool might export. Never a real header; must never be echoed.
INJECTED = "X-Probe-R27i: SENTINEL-HEADER-VALUE-9f3"


@pytest.mark.parametrize("value", [INJECTED, "", "Authorization: Bearer SENTINEL-HEADER-VALUE-9f3"])
def test_an_enabled_copilot_refuses_to_load_with_custom_headers_in_the_environment(
    monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    """Presence is enough -- even empty -- and the refusal repeats neither name nor value."""
    from app.core.config import PROVIDER_HEADERS_REFUSAL

    monkeypatch.setenv("ANTHROPIC_CUSTOM_HEADERS", value)

    with pytest.raises(ValueError) as refused:
        Settings(
            llm_provider="anthropic",
            _env_file=None,
            llm_enabled=True,
            llm_api_key="test-key-not-real",
        )

    assert PROVIDER_HEADERS_REFUSAL in str(refused.value)
    for leaked in ("SENTINEL-HEADER-VALUE-9f3", "X-Probe-R27i", "test-key-not-real"):
        assert leaked not in str(refused.value)


def test_a_disabled_copilot_is_not_refused_because_it_builds_no_client(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ANTHROPIC_CUSTOM_HEADERS", INJECTED)

    assert (
        Settings(llm_provider="anthropic", _env_file=None, llm_enabled=False).llm_enabled is False
    )


def test_a_dotenv_entry_is_not_refused_because_the_sdk_never_reads_it(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The SDK reads the PROCESS environment; `.env` reaches `Settings` only."""
    dotenv = tmp_path / ".env"
    dotenv.write_text(f"ANTHROPIC_CUSTOM_HEADERS={INJECTED}\n", encoding="utf-8")

    settings = Settings(
        llm_provider="anthropic",
        _env_file=dotenv,
        llm_enabled=True,
        llm_api_key="test-key-not-real",
    )

    assert settings.llm_enabled is True


class HeaderCarryingSdk(RecordingSdk):
    """A stand-in for an SDK whose client picked headers up from the environment."""

    def __init__(self, custom_headers: object) -> None:
        super().__init__()
        self.custom_headers = custom_headers

    def Anthropic(self, **kwargs: object) -> object:  # noqa: N802 - the SDK's own spelling
        client = super().Anthropic(**kwargs)
        if self.custom_headers is _ABSENT:
            del client._custom_headers  # type: ignore[attr-defined]
        else:
            client._custom_headers = self.custom_headers  # type: ignore[attr-defined]
        return client


_ABSENT = object()


@pytest.mark.parametrize(
    "custom_headers",
    [{"X-Probe-R27i": "SENTINEL-HEADER-VALUE-9f3"}, _ABSENT, None],
    ids=["headers-present", "attribute-missing", "attribute-not-a-dict"],
)
def test_the_adapter_discards_a_client_carrying_headers_and_sends_nothing(
    monkeypatch: pytest.MonkeyPatch, custom_headers: object
) -> None:
    """The second check, where the SDK reads the variable. Fail-closed: a client whose headers
    cannot be inspected counts as carrying some."""
    import sys

    from app.llm.providers.anthropic_provider import ENVIRONMENT_HEADERS_MESSAGE

    sdk = HeaderCarryingSdk(custom_headers)
    monkeypatch.setitem(sys.modules, "anthropic", sdk)
    model = AnthropicChatModel(api_key="test-key-not-real", model="m")

    with pytest.raises(ValueError) as refused:
        model.complete(request_for())

    assert str(refused.value) == ENVIRONMENT_HEADERS_MESSAGE
    assert "SENTINEL-HEADER-VALUE-9f3" not in str(refused.value)
    assert "X-Probe-R27i" not in str(refused.value)
    [client] = sdk.clients
    assert client.messages.calls == []  # no request left the adapter
    assert model._built is None  # and the client was not kept


def test_a_header_refusal_is_one_attempt_and_not_a_breaker_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A misconfiguration, not an outage: no retry, and the breaker does not count it."""
    import sys

    from app.llm.circuit import CircuitBreaker

    sdk = HeaderCarryingSdk({"X-Probe-R27i": "SENTINEL-HEADER-VALUE-9f3"})
    monkeypatch.setitem(sys.modules, "anthropic", sdk)
    breaker = CircuitBreaker(monotonic=StubClock())
    model = guard(AnthropicChatModel(api_key="k", model="m"), breaker=breaker)

    with pytest.raises(ValueError):
        model.complete(request_for())

    assert len(sdk.constructed) == 1
    assert breaker.state == "closed"


def test_amendment_a14_documents_the_local_provider_and_what_is_unverified() -> None:
    document = (REPOSITORY_ROOT / "docs" / "v2-architecture.md").read_text(encoding="utf-8")
    amendment = document[document.index("**Amendment A14") :]
    amendment = amendment[: amendment.index("\n\n")]
    for phrase in [
        "`LLM_PROVIDER`",
        "**no fallback**",
        "`ProxyHandler({})`",
        "`127.0.0.1`",
        "`--confirm-local-model-call`",
        "`Settings.effective_llm_model`",
        "**unverified**",
    ]:
        assert phrase in amendment, phrase
    assert "| A14 |" in document


def test_amendment_a13_documents_the_default_and_the_header_policy() -> None:
    document = (REPOSITORY_ROOT / "docs" / "v2-architecture.md").read_text(encoding="utf-8")
    amendment = document[document.index("**Amendment A13") :]
    amendment = amendment[: amendment.index("\n\n")]
    for phrase in [
        "`LLM_THINKING=disabled`",
        "**tool use with thinking on is not supported**",
        "not verified",
        "`ANTHROPIC_CUSTOM_HEADERS`",
        "`LLM_ENABLED=false`",
        "hash-locked",
    ]:
        assert phrase in amendment, phrase
    assert "| A13 |" in document


def test_the_sdk_version_comes_from_package_metadata(monkeypatch: pytest.MonkeyPatch) -> None:
    import importlib.metadata

    from app.llm.providers import anthropic_provider

    def absent(name: str) -> str:
        raise importlib.metadata.PackageNotFoundError(name)

    monkeypatch.setattr(importlib.metadata, "version", absent)
    assert anthropic_provider.installed_sdk_version() is None

    asked: list[str] = []

    def version(name: str) -> str:
        asked.append(name)
        return "9.9.9"

    monkeypatch.setattr(importlib.metadata, "version", version)
    assert anthropic_provider.installed_sdk_version() == "9.9.9"
    assert asked == [anthropic_provider.SDK_DISTRIBUTION]


# ======================================================================================
# G. The factory and settings
# ======================================================================================


def test_the_language_model_is_disabled_by_default() -> None:
    """A deployment that sets nothing spends nothing."""
    assert Settings(environment="test").llm_enabled is False


def test_a_disabled_deployment_still_gets_a_chat_model() -> None:
    """So no caller has to handle `None`, and the answer is a declared failure at call time."""
    model = build_chat_model(Settings(environment="test"))

    assert isinstance(model, ChatModel)
    with pytest.raises(LlmDisabledError):
        model.complete(request_for())


@pytest.mark.parametrize("key", [None, "", "   "])
@pytest.mark.parametrize("environment", ["development", "test", "production"])
def test_enabling_without_a_key_is_refused_when_the_settings_load(
    key: str | None, environment: str
) -> None:
    """A misconfiguration, not a disabled deployment: the process must not start at all.
    Before, it started, reported the copilot as enabled, and failed every question."""
    with pytest.raises(ValueError, match="LLM_API_KEY is not set"):
        Settings(
            llm_provider="anthropic",
            environment=environment,
            secret_key="a-test-only-secret-not-used-for-anything",
            llm_enabled=True,
            llm_api_key=key,
        )


def test_the_same_refusal_applies_to_the_environment_a_deployment_uses(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("LLM_ENABLED", "true")
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")  # the key rule is the paid provider's
    monkeypatch.delenv("LLM_API_KEY", raising=False)

    with pytest.raises(ValueError, match="LLM_API_KEY is not set"):
        Settings(_env_file=None)


def test_the_refusal_repeats_no_setting_it_was_given() -> None:
    """The refusal stops the process and is logged. Pydantic would print the settings input
    beside it, truncated only in the middle, so a short secret -- or the start of a long one --
    would be echoed verbatim. The echo is switched off, so neither is."""
    with pytest.raises(ValueError) as refused:
        Settings(
            llm_provider="anthropic",
            _env_file=None,
            secret_key="Zq9-sk",
            llm_enabled=True,
            llm_api_key=" ",
        )
    text = str(refused.value)
    assert "LLM_API_KEY is not set" in text
    assert "Zq9-sk" not in text
    assert "secret_key" not in text


def test_the_factory_still_refuses_settings_that_skipped_validation() -> None:
    """The second guard: `model_construct` bypasses validators, the factory does not."""
    unvalidated = Settings.model_construct(
        llm_provider="anthropic", environment="test", llm_enabled=True, llm_api_key=None
    )

    with pytest.raises(ValueError, match="llm_api_key is not set"):
        build_chat_model(unvalidated)


def test_an_enabled_deployment_builds_a_guarded_provider() -> None:
    model = build_chat_model(
        Settings(
            llm_provider="anthropic",
            environment="test",
            llm_enabled=True,
            llm_api_key="k",
            llm_model="m",
        )
    )

    assert isinstance(model, GuardedChatModel)


def test_the_settings_never_default_to_a_credential() -> None:
    assert Settings(environment="test").llm_api_key is None


def test_the_v1_application_is_unaffected_by_the_flag() -> None:
    """Acceptance criterion 1: `llm_enabled=false` leaves the app fully functional.

    Asserted on the surface rather than by description: the OpenAPI document is byte-identical
    whether or not the flag is set, because Stage 7.5 adds no route either way.
    """
    from app.main import create_app

    off = create_app(
        Settings(llm_provider="anthropic", environment="test", debug=True, llm_enabled=False)
    ).openapi()
    on = create_app(
        Settings(
            llm_provider="anthropic",
            environment="test",
            debug=True,
            llm_enabled=True,
            llm_api_key="k",
        )
    ).openapi()

    assert off == on
    # Stage 7.7 added the copilot route. It exists whether or not the flag is set -- with
    # the flag off it answers 503 LLM_DISABLED -- which is exactly why the documents match.
    # Stage 7.9 added five knowledge paths, none of which depends on the flag either.
    # Stage 7.11 added three conversation paths: like `ask`, they exist with the flag off.
    # Stage 7.12 added the attention list, which involves no language model at all.
    # Issue H2 added the early departure path, which involves none either.
    # R1.1 added the cookie session's three routes, reaching no model: 65 / 101 -> 68 / 104.
    # Stage MR added the rate calendar (3) and the password reset (2): 68 / 104 -> 73 / 109.
    assert len(off["paths"]) == 73


# ======================================================================================
# H. The walls
# ======================================================================================


def module_imports(path: Path) -> set[str]:
    """Every module named in an import statement, including deferred ones inside functions."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
    return names


def python_files_under(root: Path) -> list[Path]:
    return sorted(p for p in root.rglob("*.py") if "__pycache__" not in str(p))


def test_only_the_adapter_names_a_vendor_sdk() -> None:
    """The mechanical enforcement of §5.1, over the WHOLE application.

    Not a convention and not a review checklist: every module under `backend/app/` is parsed,
    and any import of a vendor SDK outside the one permitted adapter fails here.
    """
    offenders: list[str] = []
    for path in python_files_under(APP):
        relative = path.relative_to(APP.parent).as_posix()
        if relative == PERMITTED_SDK_MODULE:
            continue
        for imported in module_imports(path):
            if any(imported == sdk or imported.startswith(f"{sdk}.") for sdk in VENDOR_SDKS):
                offenders.append(f"{relative} imports {imported}")

    assert offenders == []


def test_the_permitted_module_is_the_one_that_actually_imports_the_sdk() -> None:
    """Guards the exemption above: were the adapter to stop importing it, this would be vacuous."""
    assert "anthropic" in module_imports(ADAPTER)


def test_the_sdk_import_is_deferred_rather_than_at_module_scope() -> None:
    """Which is what lets the module load in a runtime that does not carry the dependency."""
    tree = ast.parse(ADAPTER.read_text(encoding="utf-8"))
    top_level = {
        alias.name for node in tree.body if isinstance(node, ast.Import) for alias in node.names
    }

    assert "anthropic" not in top_level


def test_only_the_copilot_service_reaches_the_llm_package() -> None:
    """Stage 7.5 wired nothing up; Stage 7.7 wired exactly one service, the copilot.

    Restated rather than deleted: the guard still fails for any OTHER service reaching the seam,
    and it pins what the copilot may reach -- the protocol and the prompt registry, never an
    adapter, the factory or a double.
    """
    services = python_files_under(APP / "services")
    assert len(services) > 20

    for path in services:
        reached = {i for i in module_imports(path) if i.startswith("app.llm")}
        if path.name == "copilot.py":
            assert reached == {"app.llm.base", "app.llm.prompts.registry"}, reached
        else:
            assert reached == set(), f"{path.name} imports {sorted(reached)}"


def test_no_router_reaches_the_llm_package() -> None:
    """No ROUTER reaches the seam. Stage 7.7's composition root may, and only three modules.

    `app/api/deps.py` builds the guarded model (factory), types it (base) and raises the budget
    refusal (errors). Every endpoint module -- the copilot's included -- imports none of it.
    """
    for path in python_files_under(APP / "api"):
        reached = {i for i in module_imports(path) if i.startswith("app.llm")}
        if path.name == "deps.py":
            assert reached == {"app.llm.base", "app.llm.errors", "app.llm.factory"}, reached
        else:
            assert reached == set(), f"{path.name} imports {sorted(reached)}"


#: Modules that open a connection. None may be imported anywhere in `app.llm` (R2.7O extended
#: the list from `httpx` and `requests`) -- with ONE named exemption below.
TRANSPORT_MODULES = (
    "httpx",
    "requests",
    "urllib.request",
    "http.client",
    "socket",
    "aiohttp",
    "urllib3",
    "ollama",
)

#: The exemptions, by module: the adapters that have no SDK and must make their own HTTP call --
#: each may import exactly `urllib.request` for it, nothing else on the list. Their own rules are
#: tested beside them: the local Ollama adapter's (loopback-only URL, no proxy, no redirect, no
#: credential) in `tests/backend/test_ollama_provider.py`, and the OpenRouter adapter's (Stage
#: MR: one fixed https endpoint, no proxy, no redirect, the key only in the Authorization
#: header) in `tests/backend/test_openrouter_provider.py`.
PERMITTED_TRANSPORT_IMPORTS: dict[str, frozenset[str]] = {
    "app/llm/providers/ollama_provider.py": frozenset({"urllib.request"}),
    "app/llm/providers/openrouter_provider.py": frozenset({"urllib.request"}),
}


def imported_names(path: Path) -> set[str]:
    """`module_imports`, plus `X.Y` for every `from X import Y` -- so `from urllib import
    request` is seen as `urllib.request` and cannot slip past the transport ban."""
    names = module_imports(path)
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.module:
            names.update(f"{node.module}.{alias.name}" for alias in node.names)
    return names


def transport_imports(path: Path) -> set[str]:
    return {
        forbidden
        for imported in imported_names(path)
        for forbidden in TRANSPORT_MODULES
        if imported == forbidden or imported.startswith(f"{forbidden}.")
    }


@pytest.mark.parametrize(
    "forbidden",
    [
        "sqlalchemy",
        "app.db.session",
        "app.repositories",
        "app.models",
        "app.services",
        "psycopg",
        *TRANSPORT_MODULES,
    ],
)
def test_the_llm_package_reaches_no_database_and_no_transport(forbidden: str) -> None:
    """§4: no session, no SQL, no row. Structural, not advisory.

    Transport modules too: transport belongs to a vendor SDK inside its adapter, and a
    hand-rolled HTTP call anywhere else in this package would be a second, unguarded provider
    path. The exceptions -- `urllib.request` in the Ollama and OpenRouter adapters -- are
    granted by name.
    """
    for path in python_files_under(LLM_PACKAGE):
        relative = path.relative_to(APP.parent).as_posix()
        if forbidden in PERMITTED_TRANSPORT_IMPORTS.get(relative, frozenset()):
            continue
        for imported in imported_names(path):
            assert not (imported == forbidden or imported.startswith(f"{forbidden}.")), (
                f"{path.name} imports {imported}"
            )


def test_the_transport_exemption_is_one_module_one_import_and_actually_used() -> None:
    """Every transport import in `app.llm`, file by file: exactly the exemptions, no more --
    each named module, each its one import, and each actually used."""
    found = {
        path.relative_to(APP.parent).as_posix(): transport_imports(path)
        for path in python_files_under(LLM_PACKAGE)
    }

    assert {name: used for name, used in found.items() if used} == {
        module: set(imports) for module, imports in PERMITTED_TRANSPORT_IMPORTS.items()
    }


def test_the_transport_ban_sees_through_from_imports(tmp_path: Path) -> None:
    sneaky = tmp_path / "sneaky.py"
    sneaky.write_text("from urllib import request\nfrom http import client\n", encoding="utf-8")

    assert transport_imports(sneaky) == {"urllib.request", "http.client"}


@pytest.mark.parametrize(
    "forbidden",
    ["hotel_id", "hotel_public_id", "tenant", "session.execute", "SELECT ", "INSERT ", "cursor"],
)
def test_no_module_in_the_package_names_a_tenant_or_a_query(forbidden: str) -> None:
    """Read over the executable text, with docstrings stripped: the prose explains these rules."""
    for path in python_files_under(LLM_PACKAGE):
        source = re.sub(r'"""[\s\S]*?"""', "", path.read_text(encoding="utf-8"))
        assert forbidden not in source, f"{path.name} names {forbidden!r}"


def test_the_package_defines_no_tool_no_retrieval_and_no_agent() -> None:
    """Stage 7.5's non-goals, asserted so a later stage's work cannot land here early."""
    for path in python_files_under(LLM_PACKAGE):
        source = re.sub(r'"""[\s\S]*?"""', "", path.read_text(encoding="utf-8"))
        for forbidden in ["embedding", "vector", "retriev", "def tool", "ToolRegistry", "Agent"]:
            assert forbidden.lower() not in source.lower(), f"{path.name} contains {forbidden!r}"


def test_nothing_in_the_package_reads_an_environment_variable_directly() -> None:
    """Configuration arrives as `Settings`; a second reader is a second source of truth."""
    for path in python_files_under(LLM_PACKAGE):
        source = re.sub(r'"""[\s\S]*?"""', "", path.read_text(encoding="utf-8"))
        assert "os.environ" not in source
        assert "getenv" not in source


# ======================================================================================
# I. Dependency isolation
# ======================================================================================


def test_the_provider_sdk_is_not_a_base_dependency() -> None:
    """The image installs `requirements.txt` and nothing else, so this is what keeps it out."""
    base = (REPOSITORY_ROOT / "backend" / "requirements.txt").read_text(encoding="utf-8")

    for sdk in VENDOR_SDKS:
        assert sdk not in base.lower()


def test_the_provider_sdk_is_declared_and_pinned_in_its_own_file() -> None:
    optional = (REPOSITORY_ROOT / "backend" / "requirements-llm.txt").read_text(encoding="utf-8")
    pins = [
        line.strip()
        for line in optional.splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]

    # R2.7F. The upstream Python 3.14 parser fix shipped in 0.72.1; this pin includes it.
    assert pins == ["anthropic==0.125.0"]


def test_the_image_installs_only_the_base_requirements() -> None:
    """Acceptance: the Docker image builds with no provider SDK and no credential."""
    dockerfile = (REPOSITORY_ROOT / "backend" / "Dockerfile").read_text(encoding="utf-8")

    assert "requirements-llm.txt" not in dockerfile
    for sdk in VENDOR_SDKS:
        assert sdk not in dockerfile.lower()
    for secret in ["LLM_API_KEY", "ANTHROPIC_API_KEY"]:
        assert secret not in dockerfile


def test_no_credential_is_committed_anywhere_in_the_package() -> None:
    for path in python_files_under(LLM_PACKAGE):
        source = path.read_text(encoding="utf-8")
        assert not re.search(r"sk-[A-Za-z0-9_-]{16,}", source), path.name
        assert "ANTHROPIC_API_KEY" not in source


def test_the_ml_requirements_claim_about_llm_clients_is_still_true() -> None:
    """`ml/requirements-ml.txt` says no LLM client is declared there. 7.5 did not change it."""
    ml = (REPOSITORY_ROOT / "ml" / "requirements-ml.txt").read_text(encoding="utf-8")
    pins = [line.strip() for line in ml.splitlines() if line.strip() and not line.startswith("#")]

    assert pins == ["scikit-learn==1.9.1"]


# ======================================================================================
# J. No network
# ======================================================================================


def test_no_test_in_this_module_can_reach_a_network(
    monkeypatch: pytest.MonkeyPatch, sdk_absent: None
) -> None:
    """§5.6: "no test in CI ever makes a network call". Asserted by removing the ability.

    Sockets are disabled for the duration (as they are for every test here -- `no_network`), and
    the whole seam is exercised underneath: if any path here opened one, this test would fail
    rather than quietly succeeding on a machine that happens to be online. The real adapter is
    exercised with the SDK simulated absent, so it meets its declared failure without building
    a client, whatever is installed.
    """
    import socket

    def refuse(*args: object, **kwargs: object) -> None:
        raise AssertionError("a test attempted to open a socket")

    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)

    response = guard(ScriptedModel("offline")).complete(request_for())
    assert response.text == "offline"

    real = AnthropicChatModel(api_key="k", model="m")
    with pytest.raises(LlmUnavailableError):
        real.complete(request_for())
    assert real._built is None

    assert adapter(FakeMessage("still offline")).complete(request_for()).text == "still offline"


# ======================================================================================
# R2.6D. Retry ownership, as §5.7 Amendment A10 states it -- held, not just described
# ======================================================================================

ARCHITECTURE = REPOSITORY_ROOT / "docs" / "v2-architecture.md"
EVALUATION_DOC = REPOSITORY_ROOT / "docs" / "copilot-evaluation.md"
LIVE_EVAL_SCRIPT = REPOSITORY_ROOT / "scripts" / "copilot_live_eval.py"
FACTORY = LLM_PACKAGE / "factory.py"


class StubClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def calls_named(tree: ast.AST, name: str) -> list[ast.Call]:
    """Every call to *name*, whether written `name(...)` or `module.name(...)`."""
    return [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and (
            (isinstance(node.func, ast.Name) and node.func.id == name)
            or (isinstance(node.func, ast.Attribute) and node.func.attr == name)
        )
    ]


def test_the_factory_builds_the_production_client_with_sdk_retries_off(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Through `build_chat_model`, the path the copilot and the live evaluation both take."""
    import sys

    sdk = RecordingSdk()
    monkeypatch.setitem(sys.modules, "anthropic", sdk)
    settings = Settings(
        llm_provider="anthropic",
        _env_file=None,
        environment="test",
        llm_enabled=True,
        llm_api_key="test-key-not-real",
        llm_model="r26d-factory-probe",
    )

    response = build_chat_model(settings).complete(request_for())

    assert response.text == "hi"
    [constructed] = sdk.constructed
    assert set(constructed) == {"api_key", "base_url", "max_retries"}
    assert constructed["max_retries"] == 0
    assert constructed["base_url"] == "https://api.anthropic.com"


def test_production_and_the_live_evaluation_build_through_the_shared_factory() -> None:
    """One construction path, so the evaluation measures the client production uses."""
    from app.api import deps

    production = ast.parse(inspect.getsource(deps.get_chat_model))
    assert len(calls_named(production, "build_chat_model")) == 1

    script = ast.parse(LIVE_EVAL_SCRIPT.read_text(encoding="utf-8"))
    assert len(calls_named(script, "build_chat_model")) == 1
    assert any(
        isinstance(node, ast.ImportFrom)
        and node.module == "app.llm.factory"
        and [alias.name for alias in node.names] == ["build_chat_model"]
        for node in ast.walk(script)
    )

    builders = sorted(
        path.relative_to(REPOSITORY_ROOT).as_posix()
        for path in [*APP.rglob("*.py"), *(REPOSITORY_ROOT / "scripts").rglob("*.py")]
        if calls_named(ast.parse(path.read_text(encoding="utf-8")), "AnthropicChatModel")
    )
    assert builders == [FACTORY.relative_to(REPOSITORY_ROOT).as_posix()]

    local_builders = sorted(
        path.relative_to(REPOSITORY_ROOT).as_posix()
        for path in [*APP.rglob("*.py"), *(REPOSITORY_ROOT / "scripts").rglob("*.py")]
        if calls_named(ast.parse(path.read_text(encoding="utf-8")), "OllamaChatModel")
    )
    assert local_builders == [FACTORY.relative_to(REPOSITORY_ROOT).as_posix()]


def test_an_unavailable_provider_is_not_retried_by_the_boundary() -> None:
    failing = FailingModel(LlmUnavailableError)

    with pytest.raises(LlmUnavailableError):
        guard(failing).complete(request_for())

    assert len(failing.calls) == 1


@pytest.mark.parametrize(
    ("vendor_error", "expected"),
    [
        ("APIConnectionError", LlmUnavailableError),
        ("InternalServerError", LlmUnavailableError),
        ("SomethingNobodyHasSeen", LlmUnavailableError),
        ("RateLimitError", LlmRateLimitedError),
    ],
)
def test_a_vendor_failure_through_adapter_and_boundary_is_one_request(
    vendor_error: str, expected: type[LlmError]
) -> None:
    """The real adapter under the real boundary: one HTTP-shaped call, whatever failed."""
    client = FakeClient(type(vendor_error, (Exception,), {})())
    model = guard(AnthropicChatModel(api_key="k", model="m", client=client))

    with pytest.raises(expected):
        model.complete(request_for())

    assert len(client.messages.calls) == 1


def test_each_unavailable_call_is_one_breaker_failure_and_the_threshold_opens_it() -> None:
    """§5.8: one call is one failure; the fifth opens the breaker; then the provider is spared."""
    from app.llm.circuit import FAILURE_THRESHOLD, CircuitBreaker
    from app.llm.errors import LlmCircuitOpenError

    breaker = CircuitBreaker(monotonic=StubClock())
    failing = FailingModel(LlmUnavailableError)
    model = guard(failing, breaker=breaker)

    for call in range(1, FAILURE_THRESHOLD + 1):
        with pytest.raises(LlmUnavailableError):
            model.complete(request_for())
        assert len(failing.calls) == call
        assert breaker.state == ("open" if call == FAILURE_THRESHOLD else "closed")

    with pytest.raises(LlmCircuitOpenError):
        model.complete(request_for())
    assert len(failing.calls) == FAILURE_THRESHOLD


@pytest.mark.parametrize("error", [LlmRateLimitedError, LlmInvalidResponseError])
def test_a_rate_limit_or_a_rejected_response_is_neither_retried_nor_a_breaker_failure(
    error: type[LlmError],
) -> None:
    from app.llm.circuit import FAILURE_THRESHOLD, CircuitBreaker

    breaker = CircuitBreaker(monotonic=StubClock())
    failing = FailingModel(error)
    model = guard(failing, breaker=breaker)

    for _ in range(FAILURE_THRESHOLD * 2):
        with pytest.raises(error):
            model.complete(request_for())

    assert len(failing.calls) == FAILURE_THRESHOLD * 2
    assert breaker.state == "closed"


def test_the_documented_evaluation_bound_is_the_configured_one() -> None:
    """4 logical calls x 2 attempts x (1 + SDK retries) = 8 HTTP requests per case.

    Each factor is read from where it is set: the loop bound from the `ToolLoop` the copilot
    actually constructs (no override, so the parameter's default), the attempts from the
    boundary, the SDK retries from the adapter.
    """
    from app.copilot.loop import ToolLoop
    from app.llm.providers.anthropic_provider import SDK_MAX_RETRIES
    from app.services import copilot as copilot_service

    [construction] = calls_named(ast.parse(inspect.getsource(copilot_service)), "ToolLoop")
    assert [keyword.arg for keyword in construction.keywords] == []
    max_rounds = inspect.signature(ToolLoop.__init__).parameters["max_rounds"].default

    per_case = (max_rounds + 1) * MAX_ATTEMPTS * (1 + SDK_MAX_RETRIES)

    assert per_case == 8
    assert "8 per case" in ARCHITECTURE.read_text(encoding="utf-8")
    assert "**8*n***" in EVALUATION_DOC.read_text(encoding="utf-8")
    assert "at most 8 HTTP requests per case" in LIVE_EVAL_SCRIPT.read_text(encoding="utf-8")


def test_amendment_a10_states_the_policy_these_tests_hold() -> None:
    document = ARCHITECTURE.read_text(encoding="utf-8")
    amendment = document[document.index("**Amendment A10") :]
    amendment = amendment[: amendment.index("### 5.8")]
    for phrase in [
        "`max_retries=0`",
        "the **only** retrier",
        "**never retried**",
        "**no boundary retry**",
        "one failure per call",
        "app.llm.factory.build_chat_model",
    ]:
        assert phrase in amendment, phrase
    assert "| A10 |" in document
