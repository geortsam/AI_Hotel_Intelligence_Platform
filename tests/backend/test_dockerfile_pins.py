"""The frontend image's pins: nginx claimed once, in the Dockerfile, and Node held at 24.21.0.

Until 2026-11-29 the nginx version the runtime digest ships was written three times: in a
Dockerfile comment and twice in ``.github/workflows/ci.yml``, which is a fingerprinted retrieval
input (decision F, §12.3). So Dependabot's nginx bump (PR #3) could not pass without editing
``ci.yml`` and re-pinning the retrieval report. Now ``frontend/Dockerfile`` declares
``PINNED_NGINX_VERSION`` once, ``scripts/dockerfile_pins.py`` reads it, and both CI checks -- the
built image's ``nginx -v`` and its SBOM's nginx package -- compare against what it prints.

These tests hold:

* the real Dockerfile's claim and the full digest it pins (both read from the registry: the
  amd64 config blob fetched back by that digest reports ``NGINX_VERSION=1.31.10``);
* that ``ci.yml`` repeats no nginx version, so a bump is a Dockerfile change alone;
* every way the declaration can be missing, repeated, malformed, unpinned or inconsistent
  refuses, with a reason, instead of yielding a version;
* that Node is still 24.21.0 in the image and in every ``actions/setup-node`` -- the owner kept
  Node at 24 when Dependabot proposed 26.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from scripts import dockerfile_pins

ROOT = Path(__file__).resolve().parents[2]
DOCKERFILE = ROOT / "frontend" / "Dockerfile"
CI = ROOT / ".github" / "workflows" / "ci.yml"
AUDIT = ROOT / ".github" / "workflows" / "dependency-audit.yml"

NGINX_DIGEST = "sha256:7fc0fb4af7bf006aeb31aea88069976060f8f0a0a86b667126742cc17f4e31ae"
NODE_DIGEST = "sha256:50c8e8ca1d27439048670df5883f32d57cf81cff6233222c893fd0d9884cbd81"
NODE_VERSION = "24.21.0"

VALID = (
    "ARG PINNED_NGINX_VERSION=1.31.10\n"
    f"FROM node:24-alpine@{NODE_DIGEST} AS build\n"
    "RUN npm run build\n"
    f"FROM nginx:1.31-alpine@{NGINX_DIGEST} AS runtime\n"
)


def dockerfile() -> str:
    return DOCKERFILE.read_text(encoding="utf-8")


# --- the real files ---------------------------------------------------------------------------


def test_the_dockerfile_claims_the_version_its_pinned_digest_ships() -> None:
    assert dockerfile_pins.nginx_version(dockerfile()) == "1.31.10"
    froms = [line for line in dockerfile().splitlines() if line.startswith("FROM ")]
    assert froms == [
        f"FROM node:24-alpine@{NODE_DIGEST} AS build",
        f"FROM nginx:1.31-alpine@{NGINX_DIGEST} AS runtime",
    ]


def test_ci_repeats_no_nginx_version_and_reads_the_claim_from_the_dockerfile() -> None:
    ci = CI.read_text(encoding="utf-8")
    claim = dockerfile_pins.nginx_version(dockerfile())
    assert claim not in ci
    # No line of the workflow pairs nginx with a version number, comments included. A version is
    # three dot-separated numbers standing alone, so an address such as 172.29.0.10 is not one.
    for line in ci.splitlines():
        if "nginx" in line.lower():
            assert not re.search(r"(?<![\d.])\d+\.\d+\.\d+(?![\d.])", line), line
    assert ci.count("python3 scripts/dockerfile_pins.py nginx-version frontend/Dockerfile") == 2
    # Both FROM lines must still carry a full digest; the claim does not replace the pin.
    assert (
        "assert_all_pinned frontend/Dockerfile         \"FROM\"              '^FROM '"
        "                  2"
    ) in ci


def test_a_new_claim_in_the_dockerfile_is_the_version_ci_expects_with_no_other_edit() -> None:
    # A patch release on the same digest's line: only the declaration changes.
    patched = VALID.replace("PINNED_NGINX_VERSION=1.31.10", "PINNED_NGINX_VERSION=1.31.11")
    assert dockerfile_pins.nginx_version(patched) == "1.31.11"
    # A new release line: the tag, the digest and the declaration move together, in one file.
    moved = patched.replace("PINNED_NGINX_VERSION=1.31.11", "PINNED_NGINX_VERSION=1.33.0").replace(
        f"nginx:1.31-alpine@{NGINX_DIGEST}", "nginx:1.33-alpine@sha256:" + "a" * 64
    )
    assert dockerfile_pins.nginx_version(moved) == "1.33.0"


# --- refusals -----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        (VALID.replace("ARG PINNED_NGINX_VERSION=1.31.10\n", ""), "found 0"),
        (VALID.replace("ARG PINNED", "ARG PINNED_NGINX_VERSION=1.31.10\nARG PINNED"), "found 2"),
        (VALID.replace("=1.31.10", "=1.31"), "not <major>.<minor>.<patch>"),
        (VALID.replace("=1.31.10", "="), "not <major>.<minor>.<patch>"),
        (VALID.replace("=1.31.10", "=1.31.10-r1"), "not <major>.<minor>.<patch>"),
        (VALID.replace(f"FROM nginx:1.31-alpine@{NGINX_DIGEST} AS runtime\n", ""), "found 0"),
        (VALID + f"FROM nginx:1.31-alpine@{NGINX_DIGEST} AS second\n", "found 2"),
        (VALID.replace(f"@{NGINX_DIGEST}", ""), "is not 'FROM nginx:"),
        (VALID.replace(NGINX_DIGEST, NGINX_DIGEST[:19]), "is not 'FROM nginx:"),
        (VALID.replace(NGINX_DIGEST, NGINX_DIGEST.upper()), "is not 'FROM nginx:"),
        (VALID.replace("nginx:1.31-alpine", "nginx:1.31.10-alpine"), "is not 'FROM nginx:"),
        (VALID.replace("nginx:1.31-alpine", "nginx:1.31"), "is not 'FROM nginx:"),
        (VALID.replace(" AS runtime", ""), "is not 'FROM nginx:"),
        (VALID.replace("FROM nginx:", "from nginx:"), "is not 'FROM nginx:"),
        (VALID.replace("=1.31.10", "=1.32.0"), "not in the pinned tag's release line"),
        (VALID.replace("=1.31.10", "=11.31.10"), "not in the pinned tag's release line"),
    ],
)
def test_a_missing_ambiguous_malformed_or_unpinned_declaration_refuses(
    text: str, reason: str
) -> None:
    with pytest.raises(dockerfile_pins.PinError, match=re.escape(reason)):
        dockerfile_pins.nginx_version(text)


def test_the_command_prints_the_version_alone_or_refuses_with_status_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    good = tmp_path / "Dockerfile"
    good.write_text(VALID, encoding="utf-8")
    assert dockerfile_pins.main(["nginx-version", str(good)]) == 0
    assert capsys.readouterr() == ("1.31.10\n", "")

    bad = tmp_path / "Unpinned"
    bad.write_text(VALID.replace(f"@{NGINX_DIGEST}", ""), encoding="utf-8")
    assert dockerfile_pins.main(["nginx-version", str(bad)]) == 2
    out, err = capsys.readouterr()
    assert out == ""
    assert "is not 'FROM nginx:" in err

    assert dockerfile_pins.main(["nginx-version", str(tmp_path / "missing")]) == 2
    out, err = capsys.readouterr()
    assert out == "" and "missing" in err

    assert dockerfile_pins.main(["node-version", str(good)]) == 2
    assert dockerfile_pins.main([]) == 2
    assert capsys.readouterr().out == ""


# --- Node stays 24.21.0 ---------------------------------------------------------------------------


def test_node_is_24_21_0_in_the_image_and_in_every_setup_node() -> None:
    text = dockerfile()
    assert f"FROM node:24-alpine@{NODE_DIGEST} AS build" in text
    assert f"reports NODE_VERSION={NODE_VERSION}" in text
    assert "node:26" not in text
    for workflow, count in ((CI, 3), (AUDIT, 1)):
        versions = re.findall(r"node-version: '([^']*)'", workflow.read_text(encoding="utf-8"))
        assert versions == [NODE_VERSION] * count, workflow.name
