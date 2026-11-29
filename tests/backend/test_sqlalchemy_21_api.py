"""The application uses none of the SQLAlchemy calls that 2.1 deprecates.

SQLAlchemy 2.1.9 arrived with the python-backend update (2026-11-29). It deprecates two calls the
repositories used, and CI's backend shards warned on every use:

* ``Result.tuples()`` -- a ``Row`` is now a typed tuple, so ``execute(...).all()`` already types
  each row as ``(int, str, ...)`` and unpacks directly;
* ``Select.distinct(<expression>)`` for PostgreSQL's ``DISTINCT ON`` -- replaced by the
  ``sqlalchemy.dialects.postgresql.distinct_on`` extension, ``.ext(distinct_on(...))``, which
  compiles to the same SQL.

A deprecated call still works, so nothing else would catch one coming back; this reads the
source. ``func.distinct(x)`` (SQL's ``COUNT(DISTINCT x)``) and a bare ``.distinct()`` (plain
``SELECT DISTINCT``) are not deprecated and stay allowed.

The check is a test, not a ``filterwarnings = error`` entry, because ``pyproject.toml`` is a
fingerprinted retrieval input (decision F, section 12.3): changing it would force a re-pin.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
APPLICATION = ROOT / "backend" / "app"

TUPLES = re.compile(r"\.tuples\(\)")
#: ``.distinct(`` with an argument, unless it is ``func.distinct(``.
DISTINCT_ON = re.compile(r"(?<!func)\.distinct\(\s*[^)\s]")


def application_sources() -> list[Path]:
    return sorted(APPLICATION.rglob("*.py"))


def uses(pattern: re.Pattern[str]) -> list[str]:
    found: list[str] = []
    for path in application_sources():
        text = path.read_text(encoding="utf-8")
        found.extend(
            f"{path.relative_to(ROOT).as_posix()}:{text.count(chr(10), 0, match.start()) + 1}"
            for match in pattern.finditer(text)
        )
    return found


def test_the_scan_reads_the_application() -> None:
    names = {path.relative_to(APPLICATION).as_posix() for path in application_sources()}
    assert {"repositories/analytics.py", "repositories/ml_prediction.py"} <= names


def test_no_result_tuples() -> None:
    assert uses(TUPLES) == []


def test_distinct_on_is_the_postgresql_extension() -> None:
    assert uses(DISTINCT_ON) == []
    source = (APPLICATION / "repositories" / "ml_prediction.py").read_text(encoding="utf-8")
    assert "from sqlalchemy.dialects.postgresql import distinct_on, insert" in source
    assert source.count(".ext(\n                distinct_on(\n") == 1


@pytest.mark.parametrize(
    ("line", "deprecated"),
    [
        ("rows = session.execute(statement).tuples().all()", True),
        ("    .distinct(Model.a, Model.b)", True),
        ("    .distinct(\n        Model.a,\n    )", True),
        ("select(func.count(func.distinct(BookingRoom.id)))", False),
        ("select(Model.a).distinct()", False),
        ("statement.ext(distinct_on(Model.a))", False),
    ],
)
def test_the_patterns_tell_the_deprecated_forms_from_the_allowed_ones(
    line: str, deprecated: bool
) -> None:
    assert bool(TUPLES.search(line) or DISTINCT_ON.search(line)) is deprecated
