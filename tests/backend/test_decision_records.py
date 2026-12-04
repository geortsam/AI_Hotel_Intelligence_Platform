"""The decision register says which decisions are taken, and every summary agrees with it.

The register is §3 of ``docs/roadmap-v2.0-execution.md``: thirteen briefs, §3.1-§3.13. On
2026-11-25 the project owner decided one of them, R5 (§3.13): Academic / Professional Portfolio.
On 2026-11-28 the project owner merged PR #1 (``eb0a54b``), having accepted Dependabot's
activation on merge; the merge activated it, so R0.4a (§3.3) is decided too. On 2026-12-01 the
project owner decided the eleven that were left: R2.4 to be built (it was, 2026-12-04), R0.1 to
be released as ``v2.0.0``, and the rest closed with their reasons. These tests hold those records
in place:

* §3.13 carries the decision, its status, its authority and its scope, and keeps its ID;
* §3.3 carries its decision, status, authority and the merge that activated it;
* every other brief carries a decision record of 2026-12-01 -- decision, status, authority, date
  and outcome -- and R0.1's earlier note (the merge made no tag) stays as it was written;
* the rows R5 deferred keep their place in the matrix, marked, and each now says how it was
  closed; R2.2 and R2.4 say they are done, and how;
* the completion and closure audits count the open decisions as the register does (none), keep
  their earlier counts as recorded, and report implemented and resolved separately -- a closed
  row is never counted as built.
"""

from __future__ import annotations

import re
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
DOCS = REPOSITORY_ROOT / "docs"
REGISTER = DOCS / "roadmap-v2.0-execution.md"

DECIDED_STATUS = "- **Status:** Decided."
#: The rows R5's portfolio target deferred and the decisions of 2026-12-01 then closed. Each must
#: still be in the matrix, marked deferred, and say how it was closed.
DEFERRED_ROWS = (
    "R1.2",
    "R1.4a",
    "R2.1",
    "R2.3",
    "R3.1",
    "R3.2",
    "R3.4",
    "R4.1",
    "R4.3a",
    "R4.3b",
)
DEFERRED_MARK = "**deferred, outside the current R5 target**"
CLOSED_MARKS = ("**Closed by owner decision, 2026-12-01:**", "**Decided 2026-12-01:**")
#: The two deferred rows that are done since: R2.4 built, R2.2 by the R2.1 decision.
DONE_ROWS = {
    "R2.2": "**done by the R2.1 decision (2026-12-01)**",
    "R2.4": "**done in R2.4 (2026-12-04)**",
}
#: The briefs decided on 2026-12-01: all but §3.3 and §3.13.
DECIDED_2026_12_01 = tuple(f"3.{n}" for n in (1, 2, 4, 5, 6, 7, 8, 9, 10, 11, 12))


def flat(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"\n[ \t]*>", "\n", text))


def briefs() -> dict[str, str]:
    """Each brief of §3, by its number ("3.1" ... "3.13"), and its text."""
    text = REGISTER.read_text(encoding="utf-8")
    section = text[text.index("## 3. Decision briefs") : text.index("## 4. Stage log")]
    parts = re.split(r"^### (3\.\d+) ", section, flags=re.MULTILINE)
    return {parts[i]: parts[i + 1] for i in range(1, len(parts), 2)}


def decided() -> list[str]:
    return sorted((n for n, body in briefs().items() if DECIDED_STATUS in body), key=str)


def matrix_row(row: str) -> str:
    text = REGISTER.read_text(encoding="utf-8")
    lines = [line for line in text.splitlines() if line.startswith(f"| **{row}** ")]
    assert len(lines) == 1, row
    return lines[0]


def test_the_register_keeps_thirteen_briefs() -> None:
    assert list(briefs()) == [f"3.{n}" for n in range(1, 14)]


def test_r5_is_recorded_as_decided_by_the_project_owner() -> None:
    body = flat(briefs()["3.13"])
    assert briefs()["3.13"].startswith("Product reach (R5)")
    for field in (
        "- **Decision:** Academic / Professional Portfolio.",
        DECIDED_STATUS,
        "- **Decision authority:** Project owner.",
        "- **Scope:** University presentation, professional portfolio, GitHub showcase and "
        "technical demonstration.",
        "- **Conditions:** none.",
    ):
        assert flat(field) in body, field


def test_r04a_is_recorded_as_decided_and_activated_by_the_merge() -> None:
    body = flat(briefs()["3.3"])
    assert briefs()["3.3"].startswith("Dependabot activation (R0.4a)")
    for field in (
        "- **Decision:** Activate, as prepared.",
        DECIDED_STATUS,
        "- **Decision authority:** Project owner, who accepted activation on merge before PR #1 "
        "was merged.",
        "- **Activated:** by the merge of PR #1, `eb0a54b`, on 2026-11-28.",
        "fails the retrieval-pin gate until it is re-measured and re-pinned under §12.6.",
    ):
        assert flat(field) in body, field


def test_r5_decides_no_other_brief() -> None:
    """R5 decided only itself; every other brief was decided by the owner on its own date.

    §3.3 on 2026-11-28, the other eleven on 2026-12-01 -- each by its own record, none by R5's.
    """
    assert decided() == sorted(briefs(), key=str)
    for number in DECIDED_2026_12_01:
        assert "Decision record (2026-12-01)" in briefs()[number], number
    # R0.1: the merge of PR #1 made no tag; the 2026-12-01 decision chose one. Both are kept.
    assert flat(
        "- **Since 2026-11-28:** the project owner merged PR #1 as `eb0a54b`, a merge commit whose "
        "parents are `2a14dc6` and the tested head `9102904`. No tag was made, and none is "
        "implied: which tag, and on which commit, is still this brief's open choice."
    ) in flat(briefs()["3.1"])
    assert flat("- **Decision:** Tag `v2.0.0`, with GitHub release notes") in flat(briefs()["3.1"])


def test_every_brief_decided_on_2026_12_01_carries_a_whole_record() -> None:
    for number in DECIDED_2026_12_01:
        body = flat(briefs()[number])
        for field in (
            "**Decision record (2026-12-01).**",
            "- **Decision:** ",
            DECIDED_STATUS,
            "- **Decision authority:** Project owner.",
            "- **Date:** 2026-12-01.",
            "- **Outcome:** ",
        ):
            assert field in body, (number, field)


def test_the_rows_the_decision_defers_stay_in_the_matrix_marked() -> None:
    for row in DEFERRED_ROWS:
        line = matrix_row(row)
        assert DEFERRED_MARK in line, row
        assert any(mark in line for mark in CLOSED_MARKS), row
    for row, mark in DONE_ROWS.items():
        line = matrix_row(row)
        assert mark in line, row
        assert DEFERRED_MARK not in line, row
    r5 = matrix_row("R5")
    assert "decided 2026-11-25" in r5


def test_the_audits_count_the_open_decisions_as_the_register_does() -> None:
    open_count = len(briefs()) - len(decided())
    assert open_count == 0
    completion = flat((DOCS / "project-completion-audit.md").read_text(encoding="utf-8"))
    assert (
        f"## 5. Remaining user decisions — {open_count} open briefs, all 13 decided" in completion
    )
    assert f"**Remaining user decisions:** {open_count} open decision briefs" in completion
    closure = flat((DOCS / "project-closure-audit.md").read_text(encoding="utf-8"))
    assert f"| Open user decisions | **{open_count}** " in closure
    assert f"**Open decisions: {open_count}**, not 11." in closure
    # §16's and §13's counts are history: what was true when they were written.
    assert "**Open decisions: 11**, not 12." in closure
    assert "**Open decisions: 12**, not 13." in closure


def test_the_audits_report_implemented_and_resolved_apart() -> None:
    """A row closed by decision is resolved, never built: the two figures stay separate."""
    completion = flat((DOCS / "project-completion-audit.md").read_text(encoding="utf-8"))
    closure = flat((DOCS / "project-closure-audit.md").read_text(encoding="utf-8"))
    for text in (completion, closure):
        assert "59 / 71 = 83.1%" in text or "59 of 71 = 83.1%" in text
        assert "58 / 71 = 81.7%" in text or "58 of 71 = 81.7%" in text
        assert "71 / 71 = 100%" in text or "71 of 71 = 100%" in text
    assert "A closed row is counted as resolved, never as built." in closure
    assert "A closed row is not counted as built anywhere." in completion
    readme = (REPOSITORY_ROOT / "README.md").read_text(encoding="utf-8")
    assert "implemented 59 / 71, resolved 71 / 71" in readme
