# Scale-free demand models (Stage SF)

Stage SF replaced the three served demand models with versions that forecast on each hotel's own
scale. Before it, the served models could not tell small hotels apart: any hotel selling up to
about forty room nights a night was forecast about 166 room nights a week ahead, whatever its
history. After it, a hotel that sold ten room nights a night is forecast about ten, and a hotel
with an empty history is forecast zero.

The fix has a price, and this document states it next to the fix. On the two large hotels the
models are trained on, the new models are **less accurate than the ones they replace**, at every
horizon. They were chosen anyway because the old models failed completely on the hotels this
platform's screens are most likely to show, and a model that is somewhat worse on large hotels
and proportionate on small ones is the better trade for that use. Whether the new models are
*accurate* on real small hotels is not known: no real small-hotel data exists here (§6).

| | 7 days | 14 days | 28 days |
|---|---|---|---|
| Served model | `demand_baseline_v2` | `demand_h14_v2` | `demand_h28_v2` |
| Replaces | `demand_baseline_v1` | `demand_h14_v1` | `demand_h28_v1` |
| Canonical digest | `d4ac66ef47f3a199290d2c8c36c3fba0139706cde465e0d62b01425441812305` | `24d159b917f2b5373b7ac312a0719614e5021f206d58931ff16b6e7c5b363391` | `8b3c21d0afc99b2df1cd026107cefefb746f82e1bd9b43e07b11b056d7cb127e` |
| Inputs | the nine Stage 6.6 inputs, unchanged | Stage 7.14's, unchanged | Stage 7.14's, unchanged |
| Anchor | `demand_lag_7` | `on_books_room_nights_at_cutoff` | `on_books_room_nights_at_cutoff` |

The records:

- `ml/models/<model>/artifact.json`: what the server verifies before it loads a payload.
- `ml/models/<model>/evaluation.json`: the variants, the backtest, the held-out comparison with
  the model it replaces, and the scale checks.
- `ml/evaluations/scale_diagnostic_v1.json`: the thinning diagnostic (§6).

The protocol, `scale_free_v1`, is pinned by its checksum,
`01ed17b5c214d65717ca9c4406e9355e5a82c67b36a4ec77d72cb0052076fb5f`. The code is in
`ml/models.py` (`LevelScaledRegressor`), `ml/scale_free.py` and `ml/scale_diagnostic.py`.

## 1. The defect

The v1 models are gradient-boosted trees, and trees split a feature at thresholds learned from
the training data. The training data is two large Portuguese hotels, so every threshold sits in
the range those hotels sell. Every input below the lowest threshold lands in the same leaf, and
every history below it gets the same forecast.

`evaluation.json` records this for both generations, on flat histories with target date
2026-08-31:

| Room nights a night | 7-day v1 | 7-day v2 | 14-day v1 | 14-day v2 | 28-day v1 | 28-day v2 |
|---|---|---|---|---|---|---|
| 0 | 165.63 | 0.00 | 43.59 | 0.00 | 55.67 | 0.00 |
| 1 | 165.63 | 0.97 | 43.59 | 0.20 | 55.67 | 0.29 |
| 5 | 165.63 | 4.85 | 43.59 | 2.91 | 55.67 | 3.39 |
| 10 | 165.63 | 9.70 | 43.59 | 6.87 | 55.67 | 7.97 |
| 15 | 165.63 | 14.56 | 43.59 | 9.64 | 55.67 | 11.58 |
| 40 | 165.63 | 38.81 | 43.59 | 27.49 | 62.79 | 31.88 |
| 200 | 214.92 | 194.07 | 130.90 | 137.47 | 157.37 | 159.41 |

At 14 and 28 days the probe also sets the room nights already on the books, to half the level,
rounded down (`PROBE_RULE` in `ml/scale_free.py`). Those columns describe a hotel holding half
its usual volume in bookings, so the forecasts sit between the bookings in hand and the past
level, and the rounding is why they are not exactly proportional to it.

The defect was documented in Stage 6.6 and shown on screen as the capacity warning, but never
fixed. Stage SF fixes it.

## 2. The change

The trees are unchanged: the same `HistGradientBoostingRegressor`, the same hyper-parameters
(200 iterations, learning rate 0.05, 31 leaves, at least 20 rows a leaf, 255 bins, no early
stopping, `random_state` 0). What changed is what they are fitted to.

For each row, the **level** `L` is the mean of the row's demand-valued inputs: the lags, the
rolling means and, at 14 and 28 days, the room nights on the books. The six calendar fields are
not demand-valued and are left alone. Then:

1. Each demand-valued input is divided by `L`, so the trees see shapes, not sizes. A hotel at ten
   room nights a night and one at two hundred present the same inputs if their weeks look alike.
2. The target is learned relative to an **anchor**, one of the inputs, in units of `L`: the trees
   are fitted to `(target − anchor) / L`.
3. Each training row is weighted by `L²`. Without it, the fit would minimise error in units of
   each row's level, and a quiet day would count as much as a busy one. With it, the objective is
   squared error in room nights, as v1's was.
4. The forecast is `max(0, anchor + L · g)`, where `g` is the trees' output.

Three properties follow, and each is checked by a test and in the record:

- **Scale-equivariance.** Multiplying every demand input by `c` multiplies the forecast by `c`.
  For a power of two this holds bit for bit. The record checks factors 1/64, 1/8 and 8 on a
  64-row grid for each model, and all three are exact.
- **An empty history forecasts zero.** If every demand input is zero, the level and the anchor
  are zero, so the forecast is zero. No special case is written for it.
- **Never negative.** The floor at zero is inside the model, so it is inside the canonical digest.

Fitting refuses a row with a level of zero, and scoring refuses a negative count.

## 3. How the variant was chosen, and what that costs

The design was not fixed in advance. Several variants were fitted and measured on the public
data's rolling-origin backtest, and the one with the lowest pooled MAE was served at each
horizon. The rule (in `ml/scale_free.py`) is: lowest pooled backtest MAE, ties to the earlier
variant. It was applied after every variant had been measured.

| Horizon | Variant | Backtest MAE | Served |
|---|---|---|---|
| 7 days | ratio, unweighted | 22.481 | |
| 7 days | ratio, level-squared weights | 18.230 | |
| 7 days | anchored on `demand_lag_7`, unweighted | 22.055 | |
| 7 days | anchored on `demand_lag_7`, level-squared weights | 17.907 | yes |
| 14 days | anchored on `demand_lag_14`, level-squared weights | 10.601 | |
| 14 days | ratio, level-squared weights | 10.130 | |
| 14 days | anchored on on-the-books, level-squared weights | 10.003 | yes |
| 28 days | anchored on `demand_lag_28`, level-squared weights | 14.632 | |
| 28 days | ratio, level-squared weights | 15.044 | |
| 28 days | anchored on on-the-books, level-squared weights | 13.451 | yes |

Two costs:

- **Selection bias.** The chosen variant's figures are the best of several, measured on the same
  data that chose them. They are optimistic.
- **The held-out partitions were seen.** The validation and test numbers in §4 were looked at
  during the exploration that produced these variants. They are not an untouched hold-out, and
  R2.2's frozen hold-out (`ml/evaluations/frozen_holdout_v1.json`) still describes v1 only.

## 4. On the public data: the two large hotels

**Rolling-origin backtest.** The same protocol as v1's: an expanding window that starts with a
year of history, origins one horizon apart, scored on the days where v2, v1 and the
seasonal-naive baseline all forecast.

| Horizon | Model | Paired days | v2 MAE | v1 MAE | Naive MAE | v2 − v1 | v2 − naive |
|---|---|---|---|---|---|---|---|
| 7 days | `demand_baseline_v2` | 744 | 17.907 | 17.502 | 18.371 | +0.404 | −0.464 |
| 14 days | `demand_h14_v2` | 744 | 10.003 | 7.192 | 20.556 | +2.810 | −10.554 |
| 28 days | `demand_h28_v2` | 744 | 13.451 | 9.860 | 23.832 | +3.590 | −10.381 |

The hotels average 174.8 room nights a night. By hotel:

| Horizon | Hotel | Mean actual | v2 MAE | v1 MAE | Naive MAE |
|---|---|---|---|---|---|
| 7 days | city hotel | 194.1 | 18.48 | 19.62 | 20.50 |
| 7 days | resort hotel | 155.5 | 17.34 | 15.38 | 16.24 |
| 14 days | city hotel | 194.1 | 11.49 | 7.13 | 22.52 |
| 14 days | resort hotel | 155.5 | 8.52 | 7.26 | 18.60 |
| 28 days | city hotel | 194.1 | 15.68 | 10.31 | 26.51 |
| 28 days | resort hotel | 155.5 | 11.22 | 9.41 | 21.16 |

**Held-out partitions.** Each model fitted once on the training partition and scored on the
validation and test partitions (seen during exploration, §3):

| Horizon | Partition | Days | Mean actual | v2 MAE | v1 MAE | Naive MAE |
|---|---|---|---|---|---|---|
| 7 days | validation, 2016-11-10 to 2017-04-05 | 294 | 144.8 | 33.34 | 31.20 | 32.59 |
| 7 days | test, 2017-04-06 to 2017-08-31 | 296 | 195.0 | 9.13 | 8.00 | 8.78 |
| 14 days | validation | 294 | 144.8 | 20.47 | 11.91 | 38.75 |
| 14 days | test | 296 | 195.0 | 5.41 | 4.78 | 8.51 |
| 28 days | validation | 294 | 144.8 | 24.96 | 14.50 | 45.71 |
| 28 days | test | 296 | 195.0 | 7.40 | 5.72 | 9.44 |

What these say, plainly:

- **v2 is worse than v1 on these hotels.** Slightly at 7 days (+0.40 room nights of MAE in the
  backtest), clearly at 14 and 28 days (+2.8 and +3.6), and on every held-out partition. At 7 days
  it is better than v1 on the city hotel and worse on the resort hotel.
- **At 7 days v2 is about level with repeating last week.** It beats the seasonal-naive baseline
  by 0.46 in the backtest and loses to it on both held-out partitions.
- **At 14 and 28 days v2 has about half the baseline's error.** v1 had a third to two-fifths of
  it.
- **v2 forecasts too high on these hotels.** Its mean error over the 590 held-out days is +8.39,
  +8.22 and +10.34 room nights at 7, 14 and 28 days, where v1's is −10.73, −1.54 and −2.76
  (`ml/evaluations/scale_diagnostic_v1.json`, unthinned rows). The cause was not investigated.

## 5. The scale checks

Recorded in each `evaluation.json` under `scale`, and asserted by `tests/ml/test_scale_free_records.py`:

- equivariance is exact for factors 1/64, 1/8 and 8 on each model's 64-row probe grid;
- a history of zeros forecasts exactly zero;
- no forecast on the grid is negative;
- on the small-history probe (§1), at five target dates across 2026, v1 answers one number for
  every flat history from 1 to 15 room nights, and v2 answers a different, increasing number for
  each.

The server's own test, `test_the_model_answers_on_each_hotels_own_scale`, checks the served
7-day model the same way, and CI checks the model inside the production image.

## 6. Small hotels: what is and is not known

**Not known: accuracy on real small hotels.** The public data has two hotels, both large. No
target in it is near a ten-room hotel, and the platform has no real hotel data of any size.
Scale-equivariance makes a forecast proportionate. It does not make it accurate. Every artifact
says so, in a seventh claim, `small_hotel_accuracy_established: false`, which the server checks.

**Measured, synthetically: the thinning diagnostic.** `ml/scale_diagnostic.py` asks what each
model forecasts for a hotel selling a few room nights a night, when that hotel is one of the two
public hotels with most of its bookings removed:

1. Each of the 118,675 parsed bookings is kept with probability *p* (0.5, 0.25, 0.1, 0.05), with
   one seeded draw per booking, for seeds 1, 2 and 3.
2. The kept bookings are rebuilt into each served model's dataset, with the same code, windows
   and partitions as the committed datasets. Before thinning anything, the rebuild from every
   booking is checked against the committed datasets: 0 mismatches in 1,462 rows for each.
3. v2, v1 (refitted and verified by digest) and the seasonal-naive baseline, all fitted once on
   the full training partition, are scored on the thinned validation and test rows.

Mean over the three seeds (record checksum
`16da4383e05eb0bddeaafaa427a39141e5085e56637fedf19eb638e1bff1c2a9`):

| Kept | Mean actual | Horizon | v2 MAE | v1 MAE | Naive MAE | v2 mean error | v1 mean error |
|---|---|---|---|---|---|---|---|
| 0.5 | 84.53 | 7 days | 13.31 | 42.14 | 13.59 | +4.75 | +40.39 |
| 0.5 | 84.53 | 14 days | 7.53 | 24.20 | 14.80 | +4.51 | +23.71 |
| 0.5 | 84.53 | 28 days | 9.24 | 36.56 | 16.57 | +5.47 | +35.94 |
| 0.25 | 42.71 | 7 days | 8.45 | 99.98 | 8.20 | +2.60 | +99.98 |
| 0.25 | 42.71 | 14 days | 4.65 | 25.69 | 9.28 | +2.65 | +25.69 |
| 0.25 | 42.71 | 28 days | 5.45 | 41.41 | 9.89 | +2.84 | +41.41 |
| 0.1 | 17.03 | 7 days | 4.54 | 130.41 | 4.84 | +1.01 | +130.41 |
| 0.1 | 17.03 | 14 days | 2.43 | 32.02 | 5.20 | +1.40 | +32.02 |
| 0.1 | 17.03 | 28 days | 2.99 | 43.65 | 5.29 | +1.51 | +43.65 |
| 0.05 | 8.55 | 7 days | 3.06 | 138.89 | 3.27 | +0.26 | +138.89 |
| 0.05 | 8.55 | 14 days | 1.37 | 39.40 | 3.34 | +0.57 | +39.40 |
| 0.05 | 8.55 | 28 days | 1.80 | 48.94 | 3.54 | +0.76 | +48.94 |

What it shows:

- **The defect, measured.** v1's error grows as the hotel shrinks. From *p* = 0.1 down its mean
  error equals its MAE at every horizon: every forecast is too high. At 7 days, for hotels
  averaging 8.5 room nights a night, it is off by 139.
- **v2's error shrinks with the hotel**: 3.06 room nights at 7 days for those same hotels.
- **At 7 days v2 is level with the seasonal-naive baseline**, within about 0.3 room nights at
  every *p*, and behind it at *p* = 0.25. At 14 and 28 days it has roughly half the baseline's
  error.
- **v2 still forecasts high**, by 3 to 9 per cent of the mean.

What it does not show:

- **A thinned hotel is not a small hotel.** It is the same two hotels at lower volume, with
  their seasonality, guest mix and booking lead times. Real small hotels have their own, and
  they sell out.
- **Nothing was refitted.** The models are the full-volume ones.
- **Not reproduced in CI.** The raw source is not committed (`ml/README.md`), so CI checks the
  record's consistency and the rebuild code on the committed 300-row excerpt, not the figures.
  `python -m ml.pipelines.evaluate_scale_diagnostic --check` reproduces them where the source
  is present.

## 7. What is served and how it is pinned

- `backend/app/ml/serving.py` names the three models with their canonical digests, dataset
  digests, inputs and `SCALE_FREE_CLAIMS`. The server refuses any artifact that differs.
- The production image fits the three models in a disposable build stage with
  `ml/pipelines/build_production_scale_free_artifact.py`, which refuses the build unless 20
  values match the committed record. These include the configuration, the training extent, the
  claims, the probe predictions and the canonical digest. The fitting code and the diagnostic do
  not ship.
- CI checks the image: the three digests through the serving loader, the claims, and the scale
  properties on the shipped 7-day model.
- The v1 records stay committed. R2.2's frozen hold-out evaluation measured v1, and Stage SF
  refits each v1 model and requires its approved digest before comparing against it.
- Predictions stored by v1 keep their v1 digest. The accuracy and drift protocols score only the
  served model's digest, so they count those rows as out of scope rather than mixing two models.
  Their 40-room-night segment boundary is unchanged. It was measured on v1, and it still marks
  the range no offline evaluation reached (`backend/app/ml/accuracy_protocol.py`).

## 8. Limitations

- Less accurate than v1 on the two large hotels, at every horizon (§4).
- Biased high, by about 8 to 10 room nights on the large hotels' held-out days.
- At 7 days, no better than repeating last week, on large hotels or thinned ones.
- Not pre-registered: chosen after measuring, with the held-out partitions seen (§3).
- Accuracy on real small hotels is unmeasured, and the only small-scale evidence is synthetic (§6).
- The models never see a hotel's room count. A forecast can still exceed capacity. The server
  reports when it does and changes nothing.
- Point forecasts only, with no interval.

**Follow-up.** At 14 and 28 days the best anchor was the room nights already on the books. The
7-day model could not be measured with that anchor. It reads Stage 6.2's daily dataset, whose
on-the-books count is taken the day before the target, too late for a forecast made a week
ahead. Stage 7.14's 7-day dataset (`demand_daily_h7_v1`) records on-the-books at a seven-day
cutoff. A 7-day scale-free model anchored there is the next measurement to make. Serving it would
change the 7-day model's inputs, which Stage SF did not do.

## 9. Reproducing

```bash
PYTHONPATH=backend python -m ml.pipelines.build_scale_free_models --check       # all three, ~4 min
PYTHONPATH=backend python -m ml.pipelines.build_scale_free_models --horizon 14  # rewrite one model
PYTHONPATH=backend python -m ml.pipelines.evaluate_scale_diagnostic --check     # needs the raw source
```

The raw source is not committed; [`ml/README.md`](../ml/README.md) says how to fetch it.

`build_scale_free_models` refits every variant and the v1 predecessor, reruns the chosen
variant's backtest to confirm it is deterministic, and, with `--check`, compares content checksums
with the committed records. Without `--check` it rewrites the model's two records and writes
`model.pkl` beside them. A record's wall clock and toolchain are outside its content checksum,
and the pickle bytes may differ between machines; the canonical digest is the identity that must
match. `tests/ml/test_scale_free_records.py` makes the same comparison in the test suite.
