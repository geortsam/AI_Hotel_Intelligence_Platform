# AI / ML

> ### There is a fitted artifact here, and since Stage 6.6 something serves it.
>
> Stage 6.2 prepares an offline dataset; Stage 6.3 backtests a seasonal-naive baseline and one
> learned regressor against it; Stage 6.4 validates that measurement under a pre-declared
> acceptance policy; Stage 6.5 fits the candidate once and persists it. **The payload is never
> committed** — weights have been excluded from this repository since Stage 1, and a pickle is
> arbitrary code on load. `artifact.json` is what is committed, and the loader checks it before
> deserialising anything.
>
> Stage 6.6 put one authenticated, hotel-scoped route in front of the artifact and Stage 6.7
> packaged a regenerated copy of it into the API image, so `backend/requirements.txt` now pins the
> same `scikit-learn==1.9.1` that `requirements-ml.txt` does. No module under `backend/app`
> imports scikit-learn — or NumPy, SciPy, pandas, PyTorch, joblib or pickle — directly: the one
> approved path is `app.ml.artifact_store → ml.artifact`, behind a deferred import, and a test
> asserts there is no second one.
>
> **Being served establishes nothing about the model.** Production accuracy, reliability,
> generalisation and superiority over the statistical baseline are all still unestablished; there
> is no drift detection, no threshold and no retraining. See
> [`../docs/ml-model-card.md`](../docs/ml-model-card.md) §15.
>
> **The V1 intelligence layer is not here and is unchanged by any of this.** It is a deterministic
> statistical baseline in `backend/app/ml/timeseries.py` and `backend/app/services/intelligence.py`,
> implemented in the Python standard library: seasonal-naive day-of-week median forecasting,
> MAD-based intervals and anomaly detection, split-window trend detection, and deterministic
> insight templates. Nothing in `ml/` calls a language model. The repository's generative features
> — the copilot's language-model boundary, its read-only tool loop, lexical document retrieval with
> checked citations, and conversations (Stages 7.5–7.11) — live under `backend/app` (`llm/`,
> `copilot/`, `knowledge/`), not here; there are no embeddings, no vector database and no agent
> framework anywhere in the repository. See [`../docs/architecture.md` §5](../docs/architecture.md#5-data-and-intelligence-architecture)
> and [`../docs/development-roadmap.md`](../docs/development-roadmap.md).

All machine-learning work lives here, deliberately outside `backend/`. `.dockerignore` excluded
this directory outright until Stage 6.7; it no longer can, because the Dockerfile's disposable
middle stage regenerates the approved artifact from `ml/`. What is still excluded from the build
context is `ml/data/raw`, `ml/data/external`, `ml/notebooks` and every `.pkl`, and what reaches
the runtime image is thirteen modules — the import closure of `ml.artifact` and `ml.inference` —
and the artifact pair, never a pipeline that fits a model.

The backend loads a trained artifact and serves predictions; it never trains, and training code
never imports the web layer. The one import that crosses the boundary in the other direction is
`pipelines/` importing the pure Stage 6.1 contract from `app.ml.dataset`, so an offline dataset is
held to the same rules as one built from the production database.

## Layout

| Path | Purpose |
|---|---|
| `data/raw/` | Immutable source datasets exactly as downloaded. Never edited in place. |
| `data/processed/` | Derived, model-ready datasets produced by a pipeline. |
| `data/external/` | Third-party reference data. |
| `pipelines/` | Reproducible data-preparation, training and evaluation scripts. **Stage 6.2 added data preparation, Stage 6.3 the offline evaluation.** |
| `manifests/` | Dataset manifests. **Committed**, unlike the payloads they describe. |
| `models/` | One directory per model version: `metrics.json`, `validation.json`, `registry.json` and `artifact.json`, or, for a Stage SF model, `artifact.json` and `evaluation.json`. Weights live here too when a build has produced them; `.gitignore` names the five record names individually, so `model.pkl` is ignored rather than committed. |
| `notebooks/` | Exploration only. Findings graduate into `pipelines/` before they count. |
| `requirements-ml.txt` | The offline ML dependency. Kept separate from `backend/requirements.txt`, which pins the same scikit-learn version for serving. |

## The offline / online boundary

Training is **offline**: it reads from `data/`, writes an artifact plus its evaluation record
to `models/`, and is run by hand or in the Dockerfile's disposable build stage. Serving is
**online**: the backend loads a verified artifact and returns predictions. Nothing crosses that
line in the other direction, and no request chooses an artifact location.

A metric may only be quoted from a real evaluation run recorded in
`models/<model>/metrics.json`. If an artifact is missing, the API must fail loudly rather than
return an invented prediction.

## Current state

**Seven model records; three models are served, one per horizon.**

| Model | Status | Stage |
|---|---|---|
| `demand_baseline_v2` | **Served** at 7 days (`GET …/ml/demand-forecast`, and the copilot's `get_demand_forecast` tool through the same service), named by `APPROVED_MODEL` in `backend/app/ml/serving.py` — canonical digest `d4ac66ef…`. It reads `demand_baseline_v1`'s nine inputs relative to the hotel's own level. Being served establishes nothing about its accuracy: its record says `production_ready: false` and `small_hotel_accuracy_established: false`. | SF |
| `demand_h14_v2` | **Served** at 14 days. The scale-free successor of `demand_h14_v1`, canonical digest `24d159b9…` | SF |
| `demand_h28_v2` | **Served** at 28 days. The scale-free successor of `demand_h28_v1`, canonical digest `8b3c21d0…` | SF |
| `demand_baseline_v1` | **No longer served.** Served at 7 days from Stage 6.6 to Stage SF, canonical digest `436bf6b3…`. Kept: R2.2 measured it, and Stage SF compares against it | fitted 6.5, served 6.6 to SF |
| `demand_h7_v1` | **Offline only.** 7-day horizon, measured on `demand_daily_h7_v1`; never served | 7.14 |
| `demand_h14_v1` | **No longer served.** 14-day horizon, measured on `demand_daily_h14_v1`; served from R2.4 to Stage SF | 7.14 |
| `demand_h28_v1` | **No longer served.** 28-day horizon, measured on `demand_daily_h28_v1`; served from R2.4 to Stage SF | 7.14 |

Stage 7.14 measured its three models as offline evaluation records: four JSON records each, with
the fitted payload generated locally and never committed. R2.4 served the 14- and 28-day ones,
and Stage SF replaced them. `ml/horizons.py` and its two pipelines stay outside the
thirteen-module import closure the image ships. Each registry records `serving_enabled: false`
and `production_ready: false`, and their `acceptance_v2` PASS says each measurement followed its
protocol, not that any of them is accurate. See
[`../docs/ml-multi-horizon.md`](../docs/ml-multi-horizon.md).

**Stage SF** fits the three scale-free models and writes two records per model,
`models/<model>/artifact.json` and `evaluation.json`, plus the thinning diagnostic,
`evaluations/scale_diagnostic_v1.json`. Its estimator, `LevelScaledRegressor`, is in `models.py`,
which the image already ships; `scale_free.py`, `scale_diagnostic.py` and their pipelines stay
out of it. See [`../docs/ml-scale-free-models.md`](../docs/ml-scale-free-models.md).

**R2.2** scores the 7-day model then served, unrefitted, on its never-fitted validation and test
partitions under the pre-registered `frozen_holdout_v1` protocol (`frozen_holdout.py`,
`pipelines/evaluate_frozen_holdout.py`), and writes one record, `evaluations/frozen_holdout_v1.json`.
Nothing under `models/` is written. See
[`../docs/ml-frozen-holdout-evaluation.md`](../docs/ml-frozen-holdout-evaluation.md).
**R2.2b** (`hotel_transfer.py`, `pipelines/evaluate_hotel_transfer.py`) adds same-hotel controls
for R2.2's cross-hotel experiment under the pre-registered `hotel_transfer_v1` protocol and
writes `evaluations/hotel_transfer_v1.json`; it never loads that artifact. See
[`../docs/ml-hotel-transfer-diagnostic.md`](../docs/ml-hotel-transfer-diagnostic.md).
**R2.4** (research only) audits public hotel-demand datasets against those limitations and finds
no suitable public candidate verified yet: [`../docs/ml-public-dataset-feasibility.md`](../docs/ml-public-dataset-feasibility.md).

`requirements-ml.txt` pins scikit-learn and nothing else; CI's quality-gates job installs it (so
Python 3.14 compatibility is verified rather than assumed), and since Stage 6.7
`backend/requirements.txt` pins the same version so the API image can deserialise and score the
served artifact. Tests assert that no module under `backend/app` imports sklearn, NumPy, SciPy,
pandas, PyTorch, joblib or pickle directly, that the only path to the artifact is
`app.ml.artifact_store`, that no gradient-boosting library or deep-learning framework is imported
anywhere, and that the one language-model SDK, `anthropic` (Stage 7.5), is imported by exactly one
module, `backend/app/llm/providers/anthropic_provider.py`.

| Path | |
|---|---|
| `pipelines/offline_demand.py` | Stage 6.2 — turns a published, CC BY 4.0 hotel-booking dataset into Stage 6.1 daily demand rows |
| `pipelines/build_demand_dataset.py` | the command that acquires, verifies, builds and writes |
| `loading.py`, `metrics.py`, `models.py`, `evaluation.py`, `manifests.py` | Stage 6.3 — dataset verification, MAE/RMSE/sMAPE, the baseline and the learned model, the rolling-origin backtest, the evaluation record |
| `pipelines/evaluate_demand_model.py` | the command that backtests and writes the record |
| `policy.py`, `validation.py`, `registry.py` | Stage 6.4 — the acceptance policy (declared before the result and blind to it), robustness/regime/error analysis, the registry entry |
| `pipelines/validate_demand_model.py` | the command that validates and writes the registry |
| `artifact.py`, `inference.py` | Stage 6.5 — fitting, serialising and verifying the artifact; the offline scoring contract |
| `pipelines/build_demand_artifact.py` | the command that fits, persists and attaches the artifact |
| `manifests/demand_daily_v1.json` | the dataset's committed record: checksums, ranges, partitions, rejections |
| `models/demand_baseline_v1/metrics.json` | the **metric of record**: 54 folds, 744 predictions, both methods |
| `models/demand_baseline_v1/validation.json` | robustness, regimes, the ten worst days per method, the leakage re-check |
| `models/demand_baseline_v1/registry.json` | the registry entry: versions, checksums, metrics, acceptance result, claim flags, artifact pointer |
| `models/demand_baseline_v1/artifact.json` | the artifact's metadata: format, checksums, training extent, reproducibility digest |
| `models/demand_baseline_v1/model.pkl` | the fitted payload — **generated, never committed** |
| `horizons.py` | Stage 7.14 — horizon specs, the frozen `multi_horizon_v1` protocol, `acceptance_v2`, dataset build and measurement. **Offline only**: not in the image |
| `pipelines/build_horizon_datasets.py` | the command that builds each horizon dataset twice and refuses any difference |
| `pipelines/evaluate_horizons.py` | the command that measures each horizon and writes its four records |
| `pipelines/audit_horizon_on_books.py` | F18 — the independent audit of the three horizon datasets against the raw source; standard library only, writes nothing. **Operator-run**: see below |
| `manifests/demand_daily_h{7,14,28}_v1.json` | the three horizon datasets' committed records |
| `models/demand_h{7,14,28}_v1/` | `metrics.json`, `validation.json`, `registry.json`, `artifact.json` per offline model; `model.pkl` **generated, never committed** |
| `scale_free.py` | Stage SF — the three model specs and their variants, the frozen `scale_free_v1` protocol, the selection rule and the scale checks. **Offline only**: not in the image |
| `scale_diagnostic.py` | Stage SF — the thinning diagnostic: thin the raw bookings, rebuild each dataset, score v2, v1 and the baseline. **Offline only** |
| `pipelines/build_scale_free_models.py` | the command that measures every variant, refits v1 for comparison and writes each model's two records |
| `pipelines/build_production_scale_free_artifact.py` | the image's builder: fits one served model and refuses the build unless twenty values match its record |
| `pipelines/evaluate_scale_diagnostic.py` | the command that runs the thinning diagnostic; needs the raw source |
| `models/demand_{baseline,h14,h28}_v2/` | `artifact.json` and `evaluation.json` per served model; `model.pkl` **generated, never committed** |
| `evaluations/scale_diagnostic_v1.json` | the thinning diagnostic's record |
| `data/` | raw payload ignored; the four processed datasets (`demand_daily_v1`, `demand_daily_h{7,14,28}_v1`) are committed so the evaluations can run in CI |

```
python -m ml.pipelines.build_demand_dataset --download --verify
python -m ml.pipelines.evaluate_demand_model --verify
python -m ml.pipelines.validate_demand_model
python -m ml.pipelines.build_demand_artifact --verify
PYTHONPATH=backend python -m ml.pipelines.build_horizon_datasets --check
PYTHONPATH=backend python -m ml.pipelines.evaluate_horizons --check
PYTHONPATH=backend python -m ml.pipelines.audit_horizon_on_books
PYTHONPATH=backend python -m ml.pipelines.build_scale_free_models --check
PYTHONPATH=backend python -m ml.pipelines.evaluate_scale_diagnostic --check
```

## Verifying against the raw source

The committed datasets are frozen by digest, and CI re-measures every model record from them. Three
checks go further back, to the source the Stage 7.14 datasets were built from, and **CI runs
none of them on purpose**: the 16.9 MB raw file is not committed, not stored anywhere CI can reach, and
not downloaded by CI, whose tests never touch the network. They are offline operator checks.

1. **Get the source** — *Hotel booking demand datasets* (Antonio, de Almeida & Nunes, 2019,
   CC BY 4.0) at the TidyTuesday commit the manifests record — into
   `ml/data/raw/demand_daily_v1_source.csv`. Its SHA-256 must be
   `7c2ae42a7353905ea136e5c2287f17c92c5435826598bfbb8491c6f0c7b1fc06`; the three commands below
   verify it before reading a row and refuse any other file.
2. **Rebuild and compare** — `PYTHONPATH=backend python -m ml.pipelines.build_horizon_datasets
   --check`: each dataset built twice, byte-identical, and equal to the committed file. Success is
   `demand_daily_hN_v1: matches (<sha256>)` for 7, 14 and 28, exit 0.
3. **Audit independently** — `PYTHONPATH=backend python -m ml.pipelines.audit_horizon_on_books`:
   every committed row's on-the-books count and target recomputed night by night from the raw
   rows, with code that imports nothing from the pipeline. Success is `audit passed: 4386 rows at
   3 horizons, 0 mismatches`, exit 0; a mismatch exits 1 and is printed; a wrong source or a
   missing or altered dataset exits 2.
4. **Thin and rebuild (Stage SF)** — `PYTHONPATH=backend python -m
   ml.pipelines.evaluate_scale_diagnostic --check`: the thinning diagnostic rerun from the source
   and compared with `evaluations/scale_diagnostic_v1.json`. Before thinning anything it rebuilds
   each served model's dataset from every booking and requires it to equal the committed one.
   Success is `scale_diagnostic_v1.json reproduces`, exit 0.

A pass shows the committed datasets are what the code and an independent recount derive from the
pinned source — it guards against code drift. It says nothing about accuracy, production
accuracy or business value. CI tests the audit's machinery on the committed 300-row excerpt
(`tests/ml/test_audit_horizon_on_books.py`), which is **not** the raw-source verification. Full
procedure: [`../docs/ml-multi-horizon.md` §9](../docs/ml-multi-horizon.md#verifying-against-the-raw-source).

Detail: [`../docs/ml-training-data.md`](../docs/ml-training-data.md) for the dataset and its
provenance, [`../docs/ml-model-evaluation.md`](../docs/ml-model-evaluation.md) for the backtest,
[`../docs/ml-model-validation.md`](../docs/ml-model-validation.md) for the robustness analysis
and the acceptance result, [`../docs/ml-multi-horizon.md`](../docs/ml-multi-horizon.md) for the
three offline Stage 7.14 models, and [`../docs/ml-model-card.md`](../docs/ml-model-card.md) for the
model card — which covers the artifact, the inference contract and the trust boundary, and
states, in those words, that this is an offline research candidate and not a production
forecasting model.
