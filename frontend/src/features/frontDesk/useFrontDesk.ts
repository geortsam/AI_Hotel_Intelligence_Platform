import { useCallback, useEffect, useRef, useState } from 'react'

import { ApiError } from '@/services/api/ApiError'
import { bookingMutations, bookingService, MAX_PAGE_SIZE } from '@/services/bookings/bookingService'
import type { Booking, BookingListFilters, BookingStatus } from '@/types/booking'

/**
 * The front desk's three lists for one hotel day, each asked of the server:
 *
 * * **Arrivals** -- stays whose check-in day is today, not cancelled or a no-show;
 * * **Departures** -- stays whose check-out day is today, checked in or already out;
 * * **In house** -- every stay checked in now, whatever its dates. A guest who should have left
 *   yesterday and has not been checked out is in the house, and belongs on this list.
 *
 * Nothing here filters, counts or dates bookings itself: each list is one server query, so the
 * desk and the booking list can never disagree about who is arriving.
 */
export function frontDeskQueries(today: string): Record<DeskListId, BookingListFilters> {
  return {
    arrivals: {
      checkInFrom: today,
      checkInTo: today,
      statuses: ['pending', 'confirmed', 'checked_in'],
      sort: 'check_in_asc',
    },
    departures: {
      checkOutFrom: today,
      checkOutTo: today,
      statuses: ['checked_in', 'checked_out'],
      sort: 'check_in_asc',
    },
    inHouse: { statuses: ['checked_in'], sort: 'check_in_asc' },
  }
}

export type DeskListId = 'arrivals' | 'departures' | 'inHouse'

export interface DeskList {
  readonly bookings: readonly Booking[]
  /** The server's count, which can exceed the rows held when a list passes one page. */
  readonly total: number
}

export type FrontDeskStatus = 'idle' | 'loading' | 'ready' | 'error'

export interface DeskNotice {
  readonly tone: 'success' | 'failure'
  readonly bookingReference: string
  readonly error: ApiError | null
  readonly target: BookingStatus
}

export interface FrontDeskState {
  readonly status: FrontDeskStatus
  readonly lists: Record<DeskListId, DeskList>
  readonly error: ApiError | null
  /** The booking being moved right now, so its button can say so and no other can start. */
  readonly acting: string | null
  readonly notice: DeskNotice | null
  readonly reload: () => void
  readonly move: (booking: Booking, target: BookingStatus) => Promise<void>
  readonly dismiss: () => void
}

const EMPTY: Record<DeskListId, DeskList> = {
  arrivals: { bookings: [], total: 0 },
  departures: { bookings: [], total: 0 },
  inHouse: { bookings: [], total: 0 },
}

const ORDER: readonly DeskListId[] = ['arrivals', 'departures', 'inHouse']

export function useFrontDesk(hotelPublicId: string | null, today: string): FrontDeskState {
  const [status, setStatus] = useState<FrontDeskStatus>('idle')
  const [lists, setLists] = useState<Record<DeskListId, DeskList>>(EMPTY)
  const [error, setError] = useState<ApiError | null>(null)
  const [attempt, setAttempt] = useState(0)
  const [acting, setActing] = useState<string | null>(null)
  const [notice, setNotice] = useState<DeskNotice | null>(null)
  const inFlight = useRef(false)

  useEffect(() => {
    if (hotelPublicId === null) {
      setStatus('idle')
      setLists(EMPTY)
      return
    }
    const controller = new AbortController()
    let cancelled = false
    setStatus((current) => (current === 'ready' ? 'ready' : 'loading'))
    setError(null)

    const queries = frontDeskQueries(today)
    Promise.all(
      ORDER.map((id) =>
        bookingService.listForHotel(
          hotelPublicId,
          { page: 1, pageSize: MAX_PAGE_SIZE, filters: queries[id] },
          controller.signal,
        ),
      ),
    )
      .then((pages) => {
        if (cancelled) {
          return
        }
        if (pages.some((page) => !Array.isArray((page as { items?: unknown }).items))) {
          throw new ApiError(200, ApiError.MALFORMED_CODE, 'A desk list was not a page.')
        }
        setLists({
          arrivals: { bookings: pages[0]!.items, total: pages[0]!.total },
          departures: { bookings: pages[1]!.items, total: pages[1]!.total },
          inHouse: { bookings: pages[2]!.items, total: pages[2]!.total },
        })
        setStatus('ready')
      })
      .catch((cause: unknown) => {
        if (cancelled || controller.signal.aborted) {
          return
        }
        setLists(EMPTY)
        setError(
          cause instanceof ApiError
            ? cause
            : new ApiError(0, ApiError.NETWORK_CODE, 'The front desk could not be loaded.'),
        )
        setStatus('error')
      })

    return () => {
      cancelled = true
      controller.abort()
    }
  }, [hotelPublicId, today, attempt])

  const reload = useCallback(() => {
    setAttempt((n) => n + 1)
  }, [])

  const move = useCallback(
    async (booking: Booking, target: BookingStatus) => {
      if (inFlight.current || hotelPublicId === null) {
        return
      }
      inFlight.current = true
      setActing(booking.public_id)
      setNotice(null)
      try {
        await bookingMutations.updateStatus(hotelPublicId, booking.public_id, { status: target })
        setNotice({ tone: 'success', bookingReference: booking.reference, error: null, target })
        // Re-read all three: a check-in moves a stay from one list to another, and the server
        // decides which.
        setAttempt((n) => n + 1)
      } catch (cause: unknown) {
        setNotice({
          tone: 'failure',
          bookingReference: booking.reference,
          error:
            cause instanceof ApiError
              ? cause
              : new ApiError(0, ApiError.NETWORK_CODE, 'The status could not be changed.'),
          target,
        })
      } finally {
        inFlight.current = false
        setActing(null)
      }
    },
    [hotelPublicId],
  )

  const dismiss = useCallback(() => {
    setNotice(null)
  }, [])

  return { status, lists, error, acting, notice, reload, move, dismiss }
}
