import { useCallback, useEffect, useRef, useState } from 'react'

import { ApiError } from '@/services/api/ApiError'
import { rateService } from '@/services/rates/rateService'
import type { RateCalendar, RateCalendarUpdate, RateSuggestions } from '@/types/rate'

export type RatesStatus = 'idle' | 'loading' | 'ready' | 'error'

export interface RateChangeNotice {
  readonly tone: 'success' | 'failure'
  readonly text: string
  readonly error: ApiError | null
}

export interface RatesState {
  readonly status: RatesStatus
  readonly calendar: RateCalendar | null
  readonly suggestions: RateSuggestions | null
  readonly error: ApiError | null
  readonly saving: boolean
  readonly notice: RateChangeNotice | null
  readonly reload: () => void
  /** Send one change; `describe` says what it did, for the confirmation. */
  readonly change: (update: RateCalendarUpdate, describe: string) => Promise<boolean>
  readonly dismiss: () => void
}

/**
 * The rate calendar and its suggestions for one window of nights, read together, and the one
 * write the screen makes. After a change both are read again: a new rate moves the calendar,
 * and can retire a suggestion it answered.
 */
export function useRates(hotelPublicId: string | null, dateFrom: string, dateTo: string): RatesState {
  const [status, setStatus] = useState<RatesStatus>('idle')
  const [calendar, setCalendar] = useState<RateCalendar | null>(null)
  const [suggestions, setSuggestions] = useState<RateSuggestions | null>(null)
  const [error, setError] = useState<ApiError | null>(null)
  const [attempt, setAttempt] = useState(0)
  const [saving, setSaving] = useState(false)
  const [notice, setNotice] = useState<RateChangeNotice | null>(null)
  const inFlight = useRef(false)

  useEffect(() => {
    if (hotelPublicId === null) {
      setStatus('idle')
      setCalendar(null)
      setSuggestions(null)
      return
    }
    const controller = new AbortController()
    let cancelled = false
    setStatus((current) => (current === 'ready' ? 'ready' : 'loading'))
    setError(null)

    Promise.all([
      rateService.calendar(hotelPublicId, dateFrom, dateTo, controller.signal),
      rateService.suggestions(hotelPublicId, dateFrom, dateTo, controller.signal),
    ])
      .then(([nextCalendar, nextSuggestions]) => {
        if (cancelled) {
          return
        }
        if (
          !Array.isArray((nextCalendar as { room_types?: unknown }).room_types) ||
          !Array.isArray((nextSuggestions as { suggestions?: unknown }).suggestions)
        ) {
          throw new ApiError(200, ApiError.MALFORMED_CODE, 'The rates were not in the expected format.')
        }
        setCalendar(nextCalendar)
        setSuggestions(nextSuggestions)
        setStatus('ready')
      })
      .catch((cause: unknown) => {
        if (cancelled || controller.signal.aborted) {
          return
        }
        setCalendar(null)
        setSuggestions(null)
        setError(
          cause instanceof ApiError
            ? cause
            : new ApiError(0, ApiError.NETWORK_CODE, 'The rates could not be loaded.'),
        )
        setStatus('error')
      })

    return () => {
      cancelled = true
      controller.abort()
    }
  }, [hotelPublicId, dateFrom, dateTo, attempt])

  const reload = useCallback(() => {
    setAttempt((n) => n + 1)
  }, [])

  const change = useCallback(
    async (update: RateCalendarUpdate, describe: string): Promise<boolean> => {
      if (inFlight.current || hotelPublicId === null) {
        return false
      }
      inFlight.current = true
      setSaving(true)
      setNotice(null)
      try {
        await rateService.update(hotelPublicId, update)
        setNotice({ tone: 'success', text: describe, error: null })
        setAttempt((n) => n + 1)
        return true
      } catch (cause: unknown) {
        setNotice({
          tone: 'failure',
          text: describe,
          error:
            cause instanceof ApiError
              ? cause
              : new ApiError(0, ApiError.NETWORK_CODE, 'The rates could not be changed.'),
        })
        return false
      } finally {
        inFlight.current = false
        setSaving(false)
      }
    },
    [hotelPublicId],
  )

  const dismiss = useCallback(() => {
    setNotice(null)
  }, [])

  return { status, calendar, suggestions, error, saving, notice, reload, change, dismiss }
}
