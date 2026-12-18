# Tests

Tests live at the repository root and mirror the source layout, so a test's location tells you
what it covers.

| Path | Covers |
|---|---|
| `conftest.py` | Shared fixtures: test settings and a `TestClient`. |
| `backend/` | Backend foundation: configuration behaviour and the liveness probe. |
| `ml/` | The offline ML pipelines in `ml/`: source parsing, target derivation, coverage bounds, the seasonal-naive baseline, feature admissibility, the rolling-origin backtest, metric arithmetic, the acceptance policy, robustness and regime analysis, the model registry, the fitted artifact and its trust boundary, the offline inference contract, leakage, determinism and checksums. Reads committed fixtures and the committed dataset; downloads nothing and touches no database. |
| `evaluation/` | Stage 7.8. The copilot evaluation harness: the frozen `copilot_eval_v1` question set, a fictional hotel's fixed data, independent mechanical scorers, and a replay of hand-written reference exchanges through the real copilot stack whose report is pinned. No database, no network. Stage 7.10 added `copilot_knowledge_eval_v1` (document questions, citation measures, `knowledge_harness.py`) and defines `knowledge_retrieval_v1`, whose recall is measured over real PostgreSQL by `integration/test_knowledge_retrieval_eval.py`. Stage 7.12 added `insight_ranking.py`, which applies the frozen `insight_ranking_v1` protocol to the committed `demand_daily_v1` dataset and pins `insight_ranking_report.json`. Specified in [../docs/copilot-evaluation.md](../docs/copilot-evaluation.md); the live, paid counterpart is `scripts/copilot_live_eval.py` and never runs here. `real_retrieval.py` measures an operator-supplied corpus of real hotel documents for Stage 7.15's criterion (docs/copilot-evaluation.md §8.4); CI tests only its machinery. R2.10C added the layered retrieval evaluation of [../docs/retrieval-evaluation-decision.md](../docs/retrieval-evaluation-decision.md): the signed-off `knowledge_retrieval_v2` dataset with its schema, metrics, numeric contract and fingerprint (`retrieval_*.py`), measured on real PostgreSQL in CI shard 1 by `integration/test_knowledge_retrieval_v2_eval.py` and pinned in `retrieval_report_v2.json`; the copilot corpus's real-search snapshot (`copilot_retrieval_snapshot.py`), held to live search by `integration/test_copilot_retrieval_snapshot.py`; and `snapshot_retrieval_failure.py`, the opt-in `retrieval_failure` judged on that snapshot beside the stand-in's. |
| `mutation/` | The recorded mutation checks of Stages 7.6-7.14, F2 and F16 as a committed inventory, and the harness that re-runs them (see [Mutation checks](#mutation-checks)). `test_harness.py` runs in the normal suite: the harness's own rules, and that every inventory edit still applies and every named test still exists. |

Root-level tests import `app` because `pythonpath = ["backend"]` is set in the root
`pyproject.toml`; run pytest from the repository root.

`tests/ml/` additionally imports `ml`, and needs no configuration to do so: every directory from
`tests/` down carries an `__init__.py`, so pytest walks up to the first one that does not -- the
repository root -- and puts *that* on `sys.path`.

```bash
pytest -q
```

## Mutation checks

Stages 7.6–7.14, F2, F16, I4, F1, F2-ADR, M1, M2, F2-COMP, F3, F4, G1, H1–H4, H6–H8, R2.2, R2.2b,
R2.8AA, R2.8AC, R2.8AE, R2.8AG, R2.8AI, R2.8AK, R2.9B, R2.9K, R2.9X, R2.10A, R2.10B, R2.10C, R1.4,
R1.5, R6.2, R0.4a, R4.2, R1.3a, R3.3, R1.1, R0.2, A6, A4, A7, A2, A3, A5, A9, A8, R6.1, R5,
R0.1-docs, A9-fix, DW, PM, UI-P, NGX, PYD, SA21, R2.4, CL, DBI, OB, MR, TH and SF each broke their own guarantees on purpose and reported that a test caught every break.
Those runs are now committed, in `mutation/inventory.py`: 1255 mutations across 75 stages, 1052
with pytest killers and 203 with Vitest killers, each an exact edit plus the named tests (its
*killers*) that must fail when it is applied. The edits are the ones the stages ran; where one
had to change since, its `note` says how and why. These are counts of the inventory, not of any
run: each run reports its own killed, survived, not-run and error counts. Historically, the
inventory originally held only stages 7.6–7.14, F2 and F16: 79 mutations, 5 of them needing a
database. That older subset is all the figure 79 describes. `test_inventory_docs.py` keeps these
counts and this stage list in step with the inventory.

```bash
python -m tests.mutation --list                   # the inventory
python -m tests.mutation --stage 7.10             # one stage, or --only 7.10-M1 ...
python -m tests.mutation --require-all --database-url postgresql+psycopg://postgres:<password>@localhost:5432/<name>_test
```

- **Nothing in the checkout is edited.** The tracked files are copied to a temporary directory
  and every mutation is applied there, then reverted byte for byte before the next one;
  `frontend/node_modules` is linked in, not copied. An interrupted run leaves at worst a stale
  `ahip-mutation-*` directory in the system temp folder. The harness hashes the real files the
  inventory names before and after, and fails if any changed.
- **Killed means every killer failed.** Before any mutation, every killer must pass on the
  unmutated copy. A killer that is skipped, or never runs because the mutation broke an import,
  does not count as a kill, and a surviving mutation fails the run.
- **Databases are explicit.** 190 mutations have integration-test killers. They run only with
  `--database-url`, which must name a disposable database (`python scripts/testdb.py create
  <name>_test`), and are otherwise reported as *not run*; `--require-all`, which CI uses, turns
  that into a failure. `TEST_DATABASE_URL` is never inherited, because on a developer machine it
  may point at seeded demo data. These 187 are the mutations flagged `needs_database`, and no
  Vitest mutation is among them, so a local run with `--no-frontend` and no `--database-url`
  runs 862 mutations and reports the other 393 as *not run* (190 needing a database, 203
  frontend). CI passes a database and Node, and runs all 1255.
- **Maintenance.** `test_harness.py` fails in the normal suite as soon as a refactor moves an
  anchor or renames a killer. `python -m tests.mutation --discover --only <id>` then lists every
  test that fails under that mutation, to re-pin it.

How long a full run takes varies with the machine and with how many mutations it may run. Two CI
runs of all 328 on 2026-10-29 took 20m23s and 31m06s; those are observations, not a promise. CI
runs it in its own `Mutation checks` job, in parallel with the others.

## Frontend tests

Frontend tests are **not** here. They live beside the code they cover, as
`frontend/src/**/*.test.tsx`, and run under Vitest rather than pytest — so `pytest -q` from the
repository root does not touch them, and neither does anything in this directory.

```bash
cd frontend && npm test
```

CI runs them in their own `Frontend quality gates` job, separately from the Python suite; that
job's log reports how many there are. The count is not written here, for the reason the README
states none: a figure no test computes goes stale, as the one written here once did.
