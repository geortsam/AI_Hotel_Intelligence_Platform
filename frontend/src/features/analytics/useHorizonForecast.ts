import { useEffect, useState } from 'react'

import { mlService } from '@/services/ml/mlService'
import type { ServedHorizon } from '@/types/ml'

import { describeRefusal, type ForecastOutcome } from './useAnalyticsReport'

/**
 * The 14- or 28-day model's estimate for the report's target day (R2.4).
 *
 * The 7-day estimate arrives with the report and is not fetched again here: for 7 this returns
 * `null`, and the panel shows the report's own outcome. For 14 or 28 it asks that horizon's
 * model about the same day -- one request per choice, aborted when the choice, the hotel or the
 * day changes, so a slow answer can never overwrite a newer one.
 *
 * A refusal is an answer, exactly as for the 7-day model: `INSUFFICIENT_HISTORY` is the longer
 * horizon reaching back past what the hotel has declared observed, and renders as such.
 */
export function useHorizonForecast(
  hotelPublicId: string | null,
  targetDate: string | null,
  horizon: ServedHorizon,
): { readonly outcome: ForecastOutcome | null; readonly isLoading: boolean } {
  const [outcome, setOutcome] = useState<ForecastOutcome | null>(null)
  const [isLoading, setIsLoading] = useState(false)

  useEffect(() => {
    if (horizon === 7 || hotelPublicId === null || targetDate === null) {
      setOutcome(null)
      setIsLoading(false)
      return
    }

    const controller = new AbortController()
    setOutcome(null)
    setIsLoading(true)
    mlService
      .getDemandForecast(hotelPublicId, { targetDate, horizonDays: horizon }, controller.signal)
      .then(
        (prediction) => {
          if (!controller.signal.aborted) {
            setOutcome({ kind: 'ready', prediction })
          }
        },
        (reason: unknown) => {
          if (!controller.signal.aborted) {
            setOutcome(describeRefusal(reason))
          }
        },
      )
      .finally(() => {
        if (!controller.signal.aborted) {
          setIsLoading(false)
        }
      })

    return () => {
      controller.abort()
    }
  }, [hotelPublicId, targetDate, horizon])

  return { outcome, isLoading }
}
