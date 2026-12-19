# ML serving — the demand model behind the API

**Stage 6.6.** This document describes the one place where the offline artifact and the running
application meet. It describes no new model: `demand_baseline_v1` is exactly the artifact Stage
6.5 fitted and Stage 6.4 accepted, byte for byte, and nothing in this stage retrained, retuned,
re-selected or re-measured it.

> **Read §9 before acting on a number from this endpoint.** The model is an offline research
> candidate. It has no established production accuracy, it was fitted on two hotels from a
> published dataset whose daily demand runs to the hundreds, and it carries no hotel identity
> and no capacity normalisation. The response says all of this in its own payload.
>
> **Since R2.4 three models are served, one per horizon** — this one at 7 days, and Stage
> 7.14's `demand_h14_v1` and `demand_h28_v1` at 14 and 28. Sections 1–10 describe the 7-day
> model as Stage 6.6 built it; **§11** describes what R2.4 added and what it did not change.
>
> **Since Stage SF the three served models are scale-free successors** — `demand_baseline_v2`,
> `demand_h14_v2` and `demand_h28_v2`, reading the same inputs as the models they replace, each
> relative to the hotel's own level. **§12** describes what changed at this boundary. Where an
> earlier section names a v1 model as the one served, it records what that stage built.

---

## 1. Offline training and online inference are different things

They are separated on purpose, and the separation is the design.

| | **Offline training** | **Online inference** |
|---|---|---|
| Where | `ml/` | `backend/app/` |
| When | once, by hand, via `python -m ml.pipelines.build_demand_artifact` | per request |
| Reads | the committed CSV dataset | one hotel's realised room nights, from PostgreSQL |
| Writes | `model.pkl`, `artifact.json`, `registry.json` | nothing |
| Calls | `fit` | `predict`, and only `predict` |
| Dependencies | scikit-learn, NumPy, SciPy (`ml/requirements-ml.txt`) | none of them, directly |
| Determinism | fixed seed, fixed protocol | no clock, no randomness, no cache of answers |

Nothing in `backend/app/` fits a model. Three tests hold that: a source scan for `fit(`,
`fit_predict(` and `partial_fit(` across the serving modules; a unit test that patches all three
on the estimator class to raise and requires inference to succeed anyway; and an integration
test that does the same through a real HTTP request.

---

## 2. The layers

```
GET /hotels/{hotel_public_id}/ml/demand-forecast
    |
    |  app/api/v1/endpoints/ml_predictions.py      HTTP only. No artifact, no SQL, no features.
    v
    |  app/services/ml_serving.py                  orchestration; read-only; no FastAPI, no ORM
    |     |
    |     |-- app/services/scope.py                membership and the hotel row
    |     |-- app/repositories/ml_demand.py        ONE grouped query, bounded at the cutoff
    |     |-- app/ml/serving.py                    the approval + the Stage 6.1 features (pure)
    |     '-- app/ml/artifact_store.py             the only module that imports `ml`
    v
    |  ml/artifact.py      load_artifact()         validate, THEN deserialise
    '  ml/inference.py     predict_demand()        the Stage 6.5 contract, unchanged
```

`ml/inference.py` is called, not copied. A serving-side reimplementation of "score a row" would
be a second definition of what the model consumes, and the refusals that module exists for — a
missing column, an extra column, a permuted column list, a NaN, an infinity, a bool, a horizon
that does not match the artifact — are precisely the ones a convenience wrapper would soften.

**Exactly one module in the application imports `ml`**, and a test names it. Stage 6.5 asserted
that none did; the guard was re-pointed rather than deleted, because what made it worth having
was never the number zero but the fact that the set is enumerated.

---

## 3. The endpoint

```
GET /api/v1/hotels/{hotel_public_id}/ml/demand-forecast
    ?target_date=2026-06-01
    [&horizon_days=7]
Authorization: Bearer <token>
```

### Request

| Parameter | In | Type | Required | Notes |
|---|---|---|---|---|
| `hotel_public_id` | path | UUID | yes | The hotel's public identifier. Internal keys are never accepted or returned. |
| `target_date` | query | date | yes | The day whose occupied room nights are forecast. No default: a today-relative one would make two identical requests differ by the day they were sent. |
| `horizon_days` | query | int, 1–90 | no, defaults to 7 | Selects the model: 7, 14 or 28 days since R2.4 (§11). Any other value is a 422. |

**Nothing else is accepted, and nothing else would be honoured.** There is no parameter for an
artifact path, a filename, a model version, a feature version, a dataset, an estimator class, a
feature column or a training flag. The server owns every one of those. An unknown query
parameter is ignored by FastAPI, and a test asserts that ignoring it changes the response by
nothing at all.

`horizon_days` existed, in Stage 6.6, so that a caller who believed they were asking for a
14-day forecast was told otherwise rather than silently handed a 7-day one. Since R2.4 it is a
choice among the served horizons — 7, 14 or 28, one approved model each (§11) — and the same
rule holds for everything else: a horizon no model forecasts at is refused, never answered by
the nearest model.

### Response `200`

```json
{
  "hotel_public_id": "5c2f…",
  "target_date": "2026-06-01",
  "forecast_horizon_days": 7,
  "cutoff_date": "2026-05-25",
  "prediction_cutoff": "2026-05-26T00:00:00Z",
  "predicted_room_nights": 5.035605204724217,
  "model": {
    "model_name": "demand_baseline",
    "model_version": "demand_baseline_v2",
    "feature_version": "v1",
    "dataset_version": "v1",
    "status": "offline_research_candidate",
    "production_ready": false,
    "methodology": "Gradient-boosted regression trees …"
  },
  "features_used": ["day_of_week", …, "demand_lag_28"]
}
```

The figure above is a real one, from a hotel with a flat history of five room nights a night.
Until Stage SF the same request answered `165.83064290374983`: the §9 limitation in a single
line, and the reason this example was chosen. It is kept because the change is the point.

Three properties of that payload are deliberate:

* **It is provenance-complete.** The model, feature and dataset versions travel with the number,
  so a prediction stored by a consumer can be attributed later and invalidated when the model
  changes. A prediction without the version that produced it cannot be reproduced.
* **It states its own status.** `production_ready: false` is in the body, not only in this file.
* **It carries no wall clock.** Every other forecast response in this API has a `generated_at`;
  this one does not, because the contract is that two identical requests produce two
  byte-identical bodies and a timestamp would quietly break that.

**No internal identifier appears anywhere.** The hotel is named by the same public UUID the URL
uses, and the schema has no field a `BIGINT` key could travel in — asserted against the
generated OpenAPI document, not by inspection.

---

## 4. Authorization

The existing policy, unchanged and un-extended.

| Situation | Result |
|---|---|
| No token, or an invalid one | `401 INVALID_TOKEN` |
| Authenticated, not a member of the hotel | `404 NOT_FOUND` — "Hotel not found." |
| Authenticated, hotel does not exist | `404 NOT_FOUND` — the **same body, byte for byte** |
| Authenticated member, any role from `viewer` up | `200` |

The route reaches `get_hotel_access_policy` through `ScopeResolverDep`, which is what makes it
authenticated and membership-checked; the discovery-based authorization audit finds it and holds
it to that rule without anything being added to a list.

**No new role was introduced and none was required.** This is a read of a hotel's own
operational data, on exactly the same footing as `/analytics` and `/intelligence` beside it, and
both of those require membership alone. Inventing a higher requirement in order to produce a
403 would be a policy decision this stage has no reason to take.

**There is therefore no 403 on this route, and that is the design rather than an omission.** A
non-member gets the hotel's own 404 because a 403 would confirm the property exists, turning the
endpoint into an existence oracle for the whole estate. The rule is Stage 4.2's and is unchanged
here.

**Authorization runs first, before anything else.** The hotel is resolved and membership
established before the artifact is consulted, before a query is issued and before a feature is
computed. A test asserts the consequence: when the model is unavailable, a stranger still gets
404 rather than 503 — otherwise the error code alone would answer "does this hotel exist?"
whenever the model happened to be down.

---

## 5. Feature acquisition, and the cutoff

The model forecasts **seven days** ahead. For a target date *T*:

```
cutoff_date        = T - 7      the last day whose realised demand is known
prediction_cutoff  = midnight UTC ending cutoff_date  ( = start of T - 6 ), timezone-aware
acquisition window = [T - 28, T - 7]   inclusive, 22 days
```

Nine features, which is what the horizon admits — computed by Stage 6.3 from the horizon rather
than chosen:

| Feature | Source |
|---|---|
| `day_of_week`, `day_of_month`, `month`, `week_of_year`, `day_of_year`, `is_weekend` | the target date alone |
| `demand_lag_7`, `demand_lag_14`, `demand_lag_28` | realised occupied room nights on *T*−7, *T*−14, *T*−28 |

Six contract columns are **excluded**, each for a stated reason: `demand_lag_1` and the three
rolling means are knowable only one day ahead, which is inside a seven-day horizon;
`on_books_room_nights_at_cutoff` is reconstructed at that same one-day cutoff; and
`rooms_existing_at_cutoff` is `None` on every row of the training dataset, so it was never a
column of this model. Capacity and on-the-books information are therefore **not** inputs here,
however available they are in the database.

### How leakage is prevented

By the **bounds of the query**, not by a filter applied afterwards. `feature_window()` derives
the range from the model's own lags and horizon and its upper bound *is* the cutoff date, so the
extraction is never handed a date the forecaster is not allowed to have seen. There is no later
step that could forget to exclude one.

An integration test attacks this directly: a prediction is taken, bookings are then created on
the target day and on each of the six days between the cutoff and it, a query confirms the rows
exist, and the same prediction is taken again. It is byte-identical.

The features are assembled by `app.ml.dataset.calendar_features` and
`app.ml.dataset.lag_features` — the Stage 6.1 primitives, called rather than reimplemented. A
serving-only copy of "demand seven days ago" is how the features a model was trained on and the
features it is scored with quietly stop being the same thing.

### One query, not twenty-two

`MlDemandRepository.demand_by_date` answers the whole 22-day window in one grouped scan, for one
hotel, filtered by the same `OCCUPANCY_STATUSES` the analytics layer uses. An integration test
counts statements at the driver during a real request and requires exactly one to touch
`booking_room_nights` -- and exactly one to read the hotel's declared observation spans.

### An unobserved day is unknown; an observed empty day is zero

A lag day is known only inside one of the hotel's **declared observation periods**
(`demand_observation_periods`, migration 0016; the rule is
[ml-dataset-design.md](ml-dataset-design.md) §8). Inside one, a day with no occupied nights is a
real **0** and is scored. If any of the three lag days lies outside every declared period, the
request is refused with `422 INSUFFICIENT_HISTORY` -- however many nights were recorded for it,
because recorded rows cannot show they are all the rows there were. **No value is invented.**
Zero is a real demand value here — a hotel that sold nothing is not a hotel with no record — and
the training dataset dropped rows with an absent lag rather than imputing them, so imputing at
serving time would score a row of a kind the model was never fitted on.

An observed zero is scored by a model that never saw one in training: see §9, item 2.

The practical requirement is therefore: **each of *T*−7, *T*−14 and *T*−28 inside a declared
period.** A hotel that has declared nothing cannot be forecast at all; an operator declares a
span with `python -m app.jobs.demand_observation declare --hotel <id> --from <date> --to <date>`,
ending before the hotel's today. A target date whose lags miss the declared spans cannot be
forecast, and a different target date may well work.

---

## 6. Artifact loading

### Validate, then deserialise

A pickle executes arbitrary code when it is read, so a digest compared afterwards is a digest
compared too late. `ml.artifact.load_artifact` checks the metadata and the payload's SHA-256
**before** a byte is deserialised, and a unit test patches `deserialise_model` to raise and
requires a tampered payload to be refused anyway.

### What is checked

Before deserialisation, by the offline loader:

1. `schema_version` is `artifact_v1`
2. `model_version` is the approved one: `demand_baseline_v2` since Stage SF, `demand_baseline_v1`
   before
3. `feature_version` is `v1`
4. `dataset_sha256` is the Stage 6.2 dataset's
5. `format` is `pickle`
6. the artifact declares feature columns and a usable horizon
7. the artifact does not declare `serving_enabled`
8. the payload file exists
9. the payload's SHA-256 equals what its metadata claims

After deserialisation, by `app/ml/artifact_store.py`, against `APPROVED_MODEL`:

10. model name
11. artifact format and dataset version
12. forecast horizon is 7
13. the nine feature columns, **in order**
14. the canonical model digest: `d4ac66ef…` since Stage SF, `436bf6b3…` before
15. the claim flags, exactly: seven since Stage SF, four before
16. the **probe predictions** — the unpickled estimator is asked what it computes on a fixed
    synthetic 64-row grid, and the answer must be the one recorded when the artifact was built

Check 16 is the one that is not a comparison of two declarations. The probe predictions are an
input to the canonical digest, so agreeing on them is what ties the digest this server pinned to
the object it is actually holding rather than to the file's description of itself.

Every failure becomes `503 MODEL_UNAVAILABLE` with **one fixed sentence**. Which of the sixteen
failed is an operator's question, answered in the log; a client able to tell them apart would be
reading the server's deployment state off an error body.

### Where the approval lives, and why the artifact still says `serving_enabled: false`

The approval is `APPROVED_MODEL`, a constant in `backend/app/ml/serving.py`. The artifact is not
consulted about whether it may be served; it is only asked what it is.

That inversion is deliberate. An artifact that authorised itself would mean the file on disk
decides what the server runs, and Stage 6.5's loader refuses exactly that. Keeping
`serving_enabled: false` leaves that refusal in force, unmodified, and makes the one thing that
can authorise serving a reviewed change to application code. It also means **Stage 6.5's
artifact, registry, validation record and checksum chain were not touched by this stage** — the
payload SHA-256, the canonical digest and every committed JSON record are what Stage 6.5 left.

`production_ready`, `production_accuracy_established` and `cross_hotel_generalisation_established`
remain `false` too, and the store *requires* all four to be false: an artifact whose claims have
been edited upward is refused rather than believed. *(Since Stage SF there are seven, all
required to be false; the seventh is `small_hotel_accuracy_established`. §12.)*

### No request chooses a path

`configure()` sets the artifact location, it is module-level rather than request-scoped, and a
static test asserts that no router, schema, service or repository calls it or constructs an
`ArtifactLocation`. The default location is resolved from the `ml` package itself — there is no
setting, no environment variable and no request parameter that names an artifact.

---

## 7. Lifecycle, caching and concurrency

The artifact is loaded **at most once per process**, lazily, on the first request that needs it.

* **Serialised.** A module-level `threading.Lock` guards the load, so two requests arriving
  together on a cold process produce one load and one object. FastAPI runs a synchronous
  endpoint in a threadpool, so that is a real case, and a test drives it from sixteen threads.
* **Immutable.** `LoadedArtifact` is a frozen dataclass; nothing writes to it or to the estimator
  it carries, and inference calls `predict` and nothing else. A test scores the model twenty-five
  times and requires the probe grid to answer identically before and after.
* **Failures are cached too.** An unavailable or rejected artifact is remembered, so a missing
  file cannot become a filesystem probe on every request and a rejected artifact cannot be
  re-unpickled per request. The consequence is that fixing the artifact requires a restart, which
  is the correct trade for a serving process.

**The cache is process-wide, not per application instance.** `create_app` runs hundreds of times
in the test suite, and an `app.state` cache would make the number of loads a function of how many
applications a process had built — the same argument that puts `configure_logging` in the
lifespan rather than in the factory. It is also why the artifact is not loaded at startup: the
application must start where the ML runtime is absent, and report that per request.

---

### Measured cost

Developer machine, Python 3.14.7, scikit-learn 1.9.1. Reported because "we did not prematurely
optimise" is only a defensible position once somebody has looked.

| Step | Median | Notes |
|---|---|---|
| Artifact load, cold | **6.7 ms** | validate, unpickle 711,530 bytes, then probe 64 synthetic rows. Once per process. |
| Cached lookup | **0.2 µs** | a module-level read behind an already-set value |
| Feature assembly | **10 µs** | nine features from a 22-day mapping |
| Inference, one row | **2.2 ms** (p95 3.9 ms) | `predict` on a 1×9 matrix, dominated by scikit-learn's per-call overhead rather than by the trees |

The one grouped query is the other cost and is bounded by construction: one hotel, 22 dates, one
scan. Nothing here is optimised further, and nothing should be until a real load says which of
these numbers matters.

---

## 8. Failure modes

| Condition | Status | Code |
|---|---|---|
| Missing or invalid bearer token | 401 | `INVALID_TOKEN` |
| Hotel unknown, or caller is not a member | 404 | `NOT_FOUND` |
| `horizon_days` present but not 7 | 422 | `VALIDATION_ERROR` |
| `horizon_days` outside 1–90, or `target_date` not a date, or absent | 422 | FastAPI request validation |
| A lag day is outside the hotel's declared observation periods | 422 | `INSUFFICIENT_HISTORY` |
| ML runtime absent, artifact absent, or artifact refused | 503 | `MODEL_UNAVAILABLE` |
| The verified estimator fails to produce a prediction | 500 | `INTERNAL_ERROR` |

Every one of these leaves the API as the project's single `ErrorResponse` envelope. **No pickle
error, scikit-learn exception, SQLAlchemy exception, SQLSTATE, constraint name, table name,
filesystem path, artifact path, internal identifier, stack trace or model internal reaches a
client** — the two new error classes carry fixed sentences, and an integration test greps
several error bodies for exactly those leaks.

No second error system was introduced. `ModelUnavailableError` and `InsufficientHistoryError` are
ordinary `AppError` subclasses beside `DatabaseUnavailableError` and `ValidationError`, and are
translated by the handlers that were already there.

The last row is deliberately not a new error class. An estimator failure on a verified artifact
is an internal fault with no useful client-facing distinction, so it reaches the one generic 500
path — the chain is broken with `raise … from None` first, so the traceback the handler logs
carries no scikit-learn message.

---

## 9. Operational limitations

Stated plainly, because the endpoint's existence is not a claim that the number is good.

1. **No production accuracy is established.** Stage 6.4 accepted this model against a
   predeclared *offline* policy about reproducibility, identity and leakage — deliberately not
   about accuracy, and with no "must beat the baseline" criterion. Offline it was 17.5 MAE
   against a seasonal-naive 18.4 over 744 predictions, a gap of 0.87 room nights inside a
   per-fold spread of roughly ±50.

   *Stage 6.9 added the ability to **measure** served predictions against realised demand,
   under a protocol declared in advance. That is a measurement, not a certification: it
   evaluates no threshold, compares against no baseline and ranks nothing, and this sentence
   stands unchanged by any number it produces. See
   [ml-accuracy-measurement.md](ml-accuracy-measurement.md).*
2. **~~The model cannot tell small hotels apart.~~ Resolved by Stage SF for proportion, not
   for accuracy.** The v1 model was fitted on two hotels whose daily demand runs to the hundreds
   of room nights, it carried **no hotel identity feature and no capacity normalisation**, and
   `HistGradientBoostingRegressor` bins its inputs from the training data. The consequence,
   measured against that artifact: a flat history of **1, 3, 5, 10 or 40 room nights a night all
   produced the same prediction, ≈ 165.83 room nights**. They fell below the lowest bin edge the
   model learned. A history of 60 a night scored ≈ 133.29. **Zero was in that bin too:** since
   migration 0016 an observed empty day is a lag of `0` and is scored (§5), and a hotel that sold
   nothing was forecast about 166 room nights.

   Stage SF's models read every demand input relative to the row's own level (§12). For the same
   target date, flat histories of 0, 5, 10 and 60 room nights a night are now forecast 0, 5.04,
   10.07 and 60.43 room nights. `test_the_model_answers_on_each_hotels_own_scale` and
   `test_a_hotel_with_no_bookings_but_a_declared_span_is_forecast_from_zeros` pin it.

   **A proportionate forecast is not an accurate one.** The models were still fitted on the same
   two large hotels, they still carry no hotel identity, and on those hotels they are less
   accurate than the models they replaced. Their only small-scale evidence is synthetic: thinned
   copies of the same two hotels ([ml-scale-free-models.md](ml-scale-free-models.md) §6). Every
   served artifact says `small_hotel_accuracy_established: false`. **Cross-hotel generalisation is
   not established**, and for a small property that is what the number's limits mean in practice.

   A stored prediction whose lags are all forty or less, zero included, is still reported in the
   `below_calibration` segment of the accuracy and drift measurements. The boundary was measured
   on v1 and is kept: none of the public data's 590 held-out days falls in that range, so it is
   where no offline number says anything.

   *Capacity is reported, never applied.* The model output remains uncapped and faithful to the
   approved model. The application reports when that output exceeds the hotel's physical
   room-night capacity so users do not interpret it as a physically achievable occupancy figure.
   The response carries `available_room_nights` -- the hotel's active rooms, the one-day capacity
   on the same current-inventory basis the analytics and occupancy forecast use -- and
   `exceeds_capacity`, true exactly when `predicted_room_nights > available_room_nights` (strict,
   as the occupancy forecast's comparison is; a hotel with no active rooms exceeds its capacity
   with any positive estimate). Neither is stored. The copilot's `get_demand_forecast` tool
   passes both to its model exactly as the service computed them, and the tool's description
   tells the model that when `exceeds_capacity` is true, `predicted_room_nights` is a model
   estimate above the hotel's current capacity and must not be described as the hotel's actual
   occupancy. The Analytics screen shows an over-capacity estimate as the model's output, not as
   occupied room nights, with a note saying why.
3. **~~The shipped API image cannot serve this endpoint.~~ Resolved by Stage 6.7.** The
   production image now installs scikit-learn, carries an allowlist of thirteen `ml/` modules,
   and regenerates the approved model in a disposable build stage that refuses to produce an
   image unless twenty-two approved values match. The endpoint returns a real prediction in the
   production container, and CI proves it against real PostgreSQL. A missing or corrupted
   artifact still answers `503`. See [ml-production-runtime.md](ml-production-runtime.md).
   *(Since Stage SF the stage fits the three scale-free models instead, each checked against
   twenty values of its committed record: §12.)*
4. **Twenty-eight days of recorded occupancy are required**, specifically on *T*−7, *T*−14 and
   *T*−28. A new property, or one with a gap, is refused rather than guessed at.
5. **One hotel and one date per request.** There is no batch route and no date range, for the
   same reason the repository takes one hotel at a time: a method that answers for many is one
   edit away from a method that answers for all. Seven days means seven requests, each separately
   authorised.
6. **~~Predictions are not persisted~~ — resolved by Stage 6.8.** Every served prediction is
   now recorded with its full model identity and the nine inputs it was computed from, which is
   what a later drift or accuracy comparison would need. Stage 6.9 then built the accuracy
   half — retrospective, programmatic, and establishing nothing about production accuracy — and
   Stage 6.10 made the input and output distributions observable, which detects nothing either.
   Still absent, and still out of scope: drift *detection*, thresholds, alerting, a feedback
   loop and any retraining. See
   [ml-prediction-persistence-design.md](ml-prediction-persistence-design.md),
   [ml-accuracy-measurement.md](ml-accuracy-measurement.md) and
   [ml-drift-observation.md](ml-drift-observation.md).
7. **~~No frontend surface.~~ Resolved.** The Analytics page's demand-forecast panel calls
   `GET .../ml/demand-forecast` and shows the estimate with its limitations, and the
   forecast-performance section reads `GET .../ml/demand-predictions` -- the second route on
   this router (Stage 6.11), which reads stored predictions and scores nothing; both go through
   `frontend/src/services/ml/mlService.ts`. The copilot's `get_demand_forecast` tool calls the
   same service as the first route. See [ml-prediction-read-api.md](ml-prediction-read-api.md).
8. **The model is never retrained by the application.** A new artifact is an offline build,
   reviewed, followed by a change to `APPROVED_MODEL`.

---

## 10. What Stage 6.6 did not do

No LLM, no RAG, no agent, no recommendation, no conversational surface, no embedding, no vector
store, no prompt, no natural-language explanation. No retraining, no hyper-parameter search, no
ensemble and no new algorithm. No database migration — the schema and Alembic head
`0009_audit_booking_deleted` were untouched, and the endpoint wrote nothing. *(Stage 6.8
changed the second half of that sentence and only that half: the same endpoint now records
every prediction it serves, through migration `0010_demand_predictions`. Its request, its
response and its status codes are unchanged.)* No change to
`backend/requirements.txt`, `backend/requirements-dev.txt`, `backend/Dockerfile`,
`.dockerignore`, `docker-compose.yml` or the frontend.

---

## 11. Three horizons — R2.4

**Decided by the project owner on 2026-12-01** as the one roadmap row of the final pass to be
built: "serve the 7/14/28-day models" ([roadmap-v2.0-execution.md](roadmap-v2.0-execution.md)
§2, R2.4). Nothing was retrained, re-tuned or re-selected: the 14- and 28-day models are exactly
the artifacts [Stage 7.14](ml-multi-horizon.md) fitted and recorded, and the 7-day model is
unchanged.

### What is served

| Horizon | Model | Inputs | Canonical digest |
|---|---|---|---|
| 7 days (the default) | `demand_baseline_v1` | 6 calendar features, demand lags 7/14/28 | `436bf6b3…` |
| 14 days | `demand_h14_v1` | 6 calendar features, lags 14/28, rolling means 7/14/28, on-the-books | `37296b0a…` |
| 28 days | `demand_h28_v1` | 6 calendar features, lag 28, rolling means 7/14/28, on-the-books | `2c716f33…` |

*Stage SF replaced all three with scale-free successors that read the same inputs: §12.*

`horizon_days` now **selects** a model instead of being a declaration the server checks: 7, 14
or 28, and any other value is a `422` with one message for every path. A request still names
nothing else: the model, its version, its columns and its location all follow from
`APPROVED_MODELS` in `backend/app/ml/serving.py`, reviewed code, and no request parameter
reaches them. The response names the model that answered.

**Why the 7-day horizon keeps `demand_baseline_v1`** rather than Stage 7.14's `demand_h7_v1`:
the two were measured on different datasets, and Stage 7.14 records that they "are not
comparable". Replacing one with the other would be selecting a method, and nothing has the
evidence for that selection.

### What each horizon model reads

* **Rolling means** over whole windows ending at the model's cutoff, all-or-nothing: a day
  of a window outside every declared observation span makes the request `422
  INSUFFICIENT_HISTORY`, exactly as a missing lag does. The 28-day model therefore reads back
  55 days before the target, the 14-day model 41.
* **On-the-books** — the room nights already booked for the target date at the model's own
  cutoff, from `MlDemandRepository.on_books_room_nights_by_date` at that horizon. A night counts
  if its booking was created before the cutoff instant and not cancelled by then. Zero is a
  real value.

Serving and training build the vector with the same Stage 6.1 primitives, and a test holds the
served vector equal to the training contract's own row (`build_row`) for both models.

### On-the-books: offline and production agree, and where they differ

Stage 7.14 fitted these models on an **offline** reconstruction of on-the-books (whole days, from
lead times) and recorded that a model fitted on it "is not one that could be served against
production data unchanged". R2.4 serves them against the **production** reconstruction, so the
two definitions are now held against each other by a PostgreSQL test,
`test_the_production_on_the_books_count_is_the_offline_rule`. It checks every boundary the offline
audit's own rule (`ml/pipelines/audit_horizon_on_books.recount`) defines, at both ends of the day,
for both models:
- a booking entered any time on the cutoff day counts, and one entered the next day does not;
- a cancellation any time on or before the cutoff day takes the night off the books, and one
  the next day does not.

At day resolution they count the same nights. What remains different is stated rather than
tested away:

* **The day boundary.** Production cuts at a **UTC** midnight; the offline source counted the
  hotel's **local** days (two Portuguese hotels, UTC+0/+1). A booking made in the hour around
  midnight can fall on different sides of the cutoff in the two.
* **Status.** Both counts are status-agnostic — an upper bound on confirmed demand — because
  neither source records a booking's status history.

### Capacity

Stage 7.14 required any future serving of these models to declare a capacity rule. **The rule
is the 7-day model's, unchanged:** the response reports `available_room_nights` and sets
`exceeds_capacity` when the prediction is strictly greater, and the prediction itself is never
altered. Uncapped forecasts are the models' contract, and capping in the server would make the
stored prediction disagree with the model's output.

### Accuracy, drift and the copilot

* **Accuracy** is measured one horizon at a time: `GET …/ml/forecast-accuracy` takes the same
  `horizon_days` (default 7), and only that horizon's predictions are candidates, scored against
  that horizon's approved digest. The response's `by_model_version` names the model.
* **Drift** (`…/ml/prediction-distribution`) observes the **7-day model only**. Its reference is
  that model's own input columns; the 14- and 28-day rows are a different population and are
  not candidates (not "out of scope" predictions of the 7-day model either).
* **The copilot's demand tool** still asks the 7-day model. Its payloads are part of frozen
  evaluation material, and widening the tool is not part of R2.4.

### The image

The disposable `artifact-builder` stage refits both horizon models from their committed
horizon-matched datasets with `ml/pipelines/build_production_horizon_artifact.py` and refuses the
build unless twenty values match the committed Stage 7.14 record, the canonical digest among
them. `ml/horizons.py` stays in that stage. The runtime image probes a loaded horizon model
through `ml.artifact.column_probe_predictions`, the same grid definition, moved where the image
can use it. CI's Docker job checks all three artifacts by digest, loads the two new ones through
the server's own loader, and asks the running stack for a 14- and a 28-day forecast through nginx
and TLS.

### What this does not change

Every claim stays `false`: production readiness, production accuracy, cross-hotel
generalisation, business value, uncertainty. The Stage 7.14 offline results describe two
Portuguese hotels in 2015–2017 and nothing else (why no other public dataset could test them is
the R2.4 feasibility record, `docs/ml-public-dataset-feasibility.md`, reached from the
documentation index).
No migration, no new dependency, no change to the 7-day model, its stored predictions or its
drift reference.

---

## 12. Scale-free models — Stage SF

**Decided by the project owner on 2026-12-18:** "fix the demand model for small hotels". The
three served models were replaced by successors fitted on the same data, with the same inputs and
the same tree settings. What changed is that each row is read relative to its own level, so the
forecast is on the hotel's own scale. The design, the measurements and what they cost are in
[ml-scale-free-models.md](ml-scale-free-models.md); this section is what changed at the serving
boundary.

### What is served

| Horizon | Model | Replaces | Canonical digest |
|---|---|---|---|
| 7 days (the default) | `demand_baseline_v2` | `demand_baseline_v1` | `d4ac66ef…` |
| 14 days | `demand_h14_v2` | `demand_h14_v1` | `24d159b9…` |
| 28 days | `demand_h28_v2` | `demand_h28_v1` | `8b3c21d0…` |

Each model reads exactly the inputs of the one it replaces. Feature acquisition (§5 and §11),
the history a request needs and the `422` rules are unchanged.

### What the server checks

`APPROVED_MODELS` pins each model's version, canonical digest, dataset digest, inputs and claims.
The claims are R2.4's six plus `small_hotel_accuracy_established`, all `false`. An artifact that
drops a claim, adds one or sets one to `true` is refused like any other mismatch, with the same
`503`.

### Stored predictions and the measurements

Rows written before Stage SF keep the v1 identity they were computed with. Accuracy and drift
score only the served model's digest, so they count those rows as out of scope and never pool
them with v2's. The `below_calibration` segment keeps its forty-room-night boundary (§9 item 2).

### The image

The disposable `artifact-builder` stage fits all three models with
`ml/pipelines/build_production_scale_free_artifact.py`, which refuses the build unless twenty
values match the committed record, the canonical digest among them. The fitting modules and the
diagnostic stay in that stage. CI's Docker job checks the three digests through the server's
loader and the seven claims. It also checks two scale properties of the shipped 7-day model: an
empty history forecasts zero, and doubling a flat history doubles the forecast.

### What this does not change

Every claim stays `false`. No migration, no new dependency, and no change to a request, a
response field or a status code. The response names the model that answered, now a `_v2`. The
copilot's demand tool asks the 7-day model as before.

---

*See also:* [ml-model-card.md](ml-model-card.md) for what the model is,
[ml-model-evaluation.md](ml-model-evaluation.md) for how it was measured,
[ml-model-validation.md](ml-model-validation.md) for the acceptance record, and
[ml-dataset-design.md](ml-dataset-design.md) for the feature contract.
