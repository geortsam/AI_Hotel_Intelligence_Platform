import { AlertTriangle, Info } from 'lucide-react'
import { useState } from 'react'

import { formatCount } from '@/lib/format'
import type { ServedHorizon } from '@/types/ml'

import { HorizonSelector } from './HorizonSelector'
import type { ForecastOutcome } from './useAnalyticsReport'
import { useHorizonForecast } from './useHorizonForecast'
import styles from './DemandForecastPanel.module.css'

export interface DemandForecastPanelProps {
  /** The 7-day model's answer, from the report. Null while the request is in flight. */
  readonly outcome: ForecastOutcome | null
  readonly isLoading: boolean
  /**
   * The hotel and the day the report asked about. With both, the panel offers the 14- and
   * 28-day models too (R2.4) and asks them about the same day; without, it shows the 7-day
   * answer alone.
   */
  readonly hotelPublicId?: string | null
  readonly targetDate?: string | null
}

/**
 * The served demand model's estimate, and everything a reader needs to weigh it.
 *
 * This is the first screen in the application to call the trained model at all. It has been
 * served since Stage 6.6 and packaged into the API image since 6.7; nothing in the browser had
 * asked it anything until now.
 *
 * ## The separation this component exists to make
 *
 * Every other figure on the analytics screen is **recorded**: it happened, the database has the
 * rows. This one is **modelled**: it did not happen, and may not. Mixing the two would be the
 * single most misleading thing this screen could do, so the separation is structural rather
 * than a caption — its own panel, its own visual treatment, its own heading that says
 * "estimate", and the word "forecast" never used as a synonym for a fact.
 *
 * ## What is deliberately not shown
 *
 * * **No confidence interval.** The served model is a gradient-boosted point forecaster. It
 *   produces one number and no distribution, and drawing a band around it would be inventing
 *   uncertainty rather than reporting it. A band needs quantile regression or conformal
 *   prediction and a backtest measuring its coverage; none exists.
 * * **No accuracy claim.** The model card records `production_accuracy_established: No`, and
 *   the API's own metadata reports `production_ready: false`. Both are surfaced here, not
 *   hidden. Stage 6.9 measures error under a declared protocol and that measurement has no
 *   endpoint yet — until it does, this screen states what the model is and stops.
 * * **No up/down indicator against the recorded period.** The estimate is for a single future
 *   day and the KPIs above cover a past window; comparing them would be comparing a point to
 *   an aggregate over a different span.
 *
 * ## A refusal is an answer
 *
 * `422 INSUFFICIENT_HISTORY` is the model declining because a day its lag features read is not
 * observed — outside every period the hotel has declared its booking record complete for — which
 * is the serving stage working exactly as designed, and is what a new property will see. It
 * renders as an explanation, not as a fault, and never as a zero.
 *
 * ## An estimate above the hotel's capacity is not an occupancy
 *
 * The approved model is uncapped by contract and was fitted on hotels far larger than a small
 * property, so it can answer with more room nights than the hotel has (docs/ml-serving.md §9).
 * The server reports the hotel's capacity for the day and says when the estimate exceeds it;
 * this panel reads that verdict rather than comparing the numbers itself. The number is still
 * shown, exactly as the model produced it — but it is labelled as the model's output, not as
 * occupied room nights, and a note says why it cannot be read as one.
 *
 * ## Three horizons, three models (R2.4)
 *
 * The reader chooses how far ahead the estimate is made: 7, 14 or 28 days. The day stays the
 * same; what changes is how early the forecast is taken, and so which model answers -- one
 * approved model per horizon on the server. The 14- and 28-day models also read the room nights
 * already booked for that day by their cutoff. Every rule above holds for all three, and the
 * panel names the model that answered rather than the horizon that was asked for.
 */
export function DemandForecastPanel({
  outcome,
  isLoading,
  hotelPublicId = null,
  targetDate = null,
}: DemandForecastPanelProps) {
  const [horizon, setHorizon] = useState<ServedHorizon>(7)
  const longer = useHorizonForecast(hotelPublicId, targetDate, horizon)
  const shown = horizon === 7 ? { outcome, isLoading } : longer
  const canChoose = hotelPublicId !== null && targetDate !== null
  const pending = shown.isLoading || shown.outcome === null

  return (
    <div className={styles.panel} aria-busy={pending ? 'true' : undefined}>
      {canChoose ? <HorizonSelector value={horizon} onChange={setHorizon} /> : null}
      <Estimate outcome={pending ? null : shown.outcome} horizon={horizon} />
    </div>
  )
}

function Estimate({
  outcome,
  horizon,
}: {
  readonly outcome: ForecastOutcome | null
  readonly horizon: ServedHorizon
}) {
  if (outcome === null) {
    return (
      <>
        <p className={styles.eyebrow}>Modelled estimate</p>
        <p className={styles.pending}>Asking the model…</p>
      </>
    )
  }

  if (outcome.kind === 'unavailable') {
    return (
      <>
        <p className={styles.eyebrow}>Modelled estimate</p>
        <p className={styles.unavailableTitle}>No estimate for tomorrow</p>
        <p className={styles.unavailableDetail}>{outcome.detail}</p>
        <p className={styles.note}>
          {outcome.code !== 'INSUFFICIENT_HISTORY'
            ? 'The model did not answer. Nothing is estimated in its place.'
            : horizon === 7
              ? 'The model reads occupancy from three earlier dates, and only from dates whose complete booking record has been declared. Where one of them has not, it declines rather than guessing.'
              : `The ${horizon}-day model reads occupancy across the four weeks before its cutoff, and only from dates whose complete booking record has been declared. Where one of them has not, it declines rather than guessing.`}
        </p>
      </>
    )
  }

  const { prediction } = outcome
  const { model } = prediction
  const overCapacity = prediction.exceeds_capacity === true
  const readsOnTheBooks = prediction.features_used.includes('on_books_room_nights_at_cutoff')

  return (
    <>
      <p className={styles.eyebrow}>Modelled estimate — not a recorded figure</p>

      <p className={styles.targetDate}>
        {overCapacity ? 'Model output for ' : 'Occupied room nights on '}
        <strong>{formatDay(prediction.target_date)}</strong>
      </p>

      {/* One decimal, through `Intl` rather than `toFixed`. The model emits a float at full
          precision and showing all of it would imply a resolution the estimate does not have.
          `Intl` is how every other figure in this application is formatted, and it keeps the
          rounding in one well-understood place. */}
      <p className={styles.value}>{formatRoomNights(prediction.predicted_room_nights)}</p>

      {overCapacity ? (
        <div className={styles.capacity} role="note" aria-label="Estimate above capacity">
          <AlertTriangle className={styles.capacityIcon} size={15} aria-hidden="true" />
          <div>
            <p className={styles.capacityTitle}>Above this hotel&rsquo;s capacity</p>
            <p className={styles.capacityDetail}>
              {prediction.available_room_nights === 0
                ? 'This hotel has no active rooms, so no occupancy is possible that day.'
                : `This hotel can hold ${formatCount(prediction.available_room_nights)} room nights that day, so the estimate cannot be read as its occupancy.`}{' '}
              The model was trained on much larger hotels and is not limited by capacity. The
              number is shown exactly as the model produced it.
            </p>
          </div>
        </div>
      ) : null}

      <p className={styles.caption}>
        Forecast {prediction.forecast_horizon_days} days ahead, using demand recorded up to{' '}
        {formatDay(prediction.cutoff_date)}
        {readsOnTheBooks ? ' and the room nights already booked for that day by then' : ''}.
        Nothing booked after that influenced it.
      </p>

      <dl className={styles.provenance}>
        <div className={styles.provenanceRow}>
          <dt>Model</dt>
          <dd>{model.model_version}</dd>
        </div>
        <div className={styles.provenanceRow}>
          <dt>Features</dt>
          <dd>{model.feature_version}</dd>
        </div>
        <div className={styles.provenanceRow}>
          <dt>Dataset</dt>
          <dd>{model.dataset_version}</dd>
        </div>
        <div className={styles.provenanceRow}>
          <dt>Status</dt>
          <dd>{model.status.replace(/_/g, ' ')}</dd>
        </div>
      </dl>

      <p className={styles.boundary}>
        <Info className={styles.boundaryIcon} size={15} aria-hidden="true" />
        <span>
          {model.production_ready
            ? 'This model is marked production ready.'
            : 'This model is not production ready and its accuracy against real hotels has not been established. Treat the number as an estimate to weigh, not a figure to plan against.'}
        </span>
      </p>
    </>
  )
}

/**
 * The estimate, to one decimal place.
 *
 * `Intl.NumberFormat`, not `toFixed`: the same formatter every other number on the screen goes
 * through, and the only place this value's displayed resolution is decided. The underlying
 * float is never modified, re-parsed or arithmetic'd — it is read once and formatted once.
 */
function formatRoomNights(value: number, locale = 'en-GB'): string {
  return new Intl.NumberFormat(locale, {
    minimumFractionDigits: 1,
    maximumFractionDigits: 1,
  }).format(value)
}

/** `2026-12-01` → `1 Dec 2026`. UTC, because the server's dates carry no time. */
function formatDay(iso: string): string {
  const [year, month, day] = iso.split('-').map(Number) as [number, number, number]
  return new Intl.DateTimeFormat('en-GB', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    timeZone: 'UTC',
  }).format(new Date(Date.UTC(year, month - 1, day)))
}
