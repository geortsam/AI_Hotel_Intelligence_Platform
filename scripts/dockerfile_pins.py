"""The nginx version ``frontend/Dockerfile`` claims for its runtime image, read from the file.

Usage::

    python scripts/dockerfile_pins.py nginx-version frontend/Dockerfile

prints the claimed version (``1.31.10``) and nothing else, or prints why it cannot and exits 2.

The Dockerfile is the one place the claim is written. CI asks this script for it, then asserts
that the built image's ``nginx -v`` and its SBOM's nginx package both report exactly that
version, so moving the runtime image is a change to the Dockerfile alone: no version is
repeated in ``.github/workflows/ci.yml``, which is a fingerprinted retrieval input (decision F,
§12.3) and would otherwise need a §12.6 re-pin for every nginx bump.

The file must hold, exactly once each:

* ``ARG PINNED_NGINX_VERSION=<major>.<minor>.<patch>``, the version the digest ships; and
* ``FROM nginx:<major>.<minor>-alpine@sha256:<64 hex digits> AS runtime``, the pin itself.

Anything else refuses rather than guesses: a missing or repeated declaration, a version that is
not three numbers, a ``FROM`` without a full digest, a tag of another form, or a claim from
another release line than the tag's (``1.32.0`` beside ``nginx:1.31-alpine``) -- the last is
what a digest bump that forgot the claim looks like. Whether the claim is the version the
digest really ships is not something a file can say; CI checks that against the built image.

Standard library only, and Python 3.12 syntax, so it runs on the runner's own interpreter before
any environment is set up.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

CLAIM = re.compile(r"^ARG PINNED_NGINX_VERSION=(?P<value>\S*)\s*$")
VERSION = re.compile(r"^(?P<series>\d+\.\d+)\.\d+$")
NGINX_FROM = re.compile(r"^FROM\s+nginx:", re.IGNORECASE)
PINNED_FROM = re.compile(
    r"^FROM nginx:(?P<series>\d+\.\d+)-alpine@sha256:[0-9a-f]{64} AS runtime\s*$"
)


class PinError(ValueError):
    """The Dockerfile does not state the nginx pin in the one form this script accepts."""


def nginx_version(text: str) -> str:
    """The nginx version *text* (a Dockerfile) claims for its digest-pinned runtime image."""
    lines = text.splitlines()
    claims = [match for line in lines if (match := CLAIM.match(line))]
    if len(claims) != 1:
        raise PinError(f"expected one 'ARG PINNED_NGINX_VERSION=' line, found {len(claims)}")
    value = claims[0].group("value")
    version = VERSION.match(value)
    if version is None:
        raise PinError(f"PINNED_NGINX_VERSION is {value!r}, not <major>.<minor>.<patch>")

    images = [line for line in lines if NGINX_FROM.match(line)]
    if len(images) != 1:
        raise PinError(f"expected one 'FROM nginx:' line, found {len(images)}")
    image = PINNED_FROM.match(images[0])
    if image is None:
        raise PinError(
            "the nginx FROM is not 'FROM nginx:<major>.<minor>-alpine@sha256:<64 hex> "
            f"AS runtime': {images[0]!r}"
        )
    if image.group("series") != version.group("series"):
        raise PinError(
            f"PINNED_NGINX_VERSION {value} is not in the pinned tag's release line, "
            f"nginx:{image.group('series')}-alpine"
        )
    return value


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[0] != "nginx-version":
        print("usage: dockerfile_pins.py nginx-version DOCKERFILE", file=sys.stderr)
        return 2
    path = Path(argv[1])
    try:
        version = nginx_version(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, PinError) as error:
        print(f"dockerfile_pins: {path}: {error}", file=sys.stderr)
        return 2
    print(version)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
