import { shiftDate } from '@/features/dashboard/period'
import type { BookingListFilters, BookingSort, BookingStatus } from '@/types/booking'

/**
 * The booking list's filter bar, as state, and its translation into the API's query.
 *
 * Every filter runs on the server: the search reaches every booking of the property, not the
 * page on screen, and the total the pager shows counts every match.
 */

export type StatusFilter = 'all' | BookingStatus

/** The date shortcuts a front desk reaches for, plus a free range. */
export type DatePreset =
  | 'any'
  | 'arriving_today'
  | 'departing_today'
  | 'staying_tonight'
  | 'arriving_next_7_days'
  | 'custom'

export interface BookingFilterState {
  /** Guest name or email, confirmation number or channel reference. */
  readonly search: string
  readonly status: StatusFilter
  readonly dates: DatePreset
  /** The custom stay range, `YYYY-MM-DD`; used only when `dates` is `custom`. */
  readonly from: string
  readonly to: string
  readonly sort: BookingSort
}

export const EMPTY_FILTERS: BookingFilterState = {
  search: '',
  status: 'all',
  dates: 'any',
  from: '',
  to: '',
  sort: 'check_in_desc',
}

export const DATE_PRESETS: readonly { readonly value: DatePreset; readonly label: string }[] = [
  { value: 'any', label: 'Any dates' },
  { value: 'arriving_today', label: 'Arriving today' },
  { value: 'departing_today', label: 'Departing today' },
  { value: 'staying_tonight', label: 'Staying tonight' },
  { value: 'arriving_next_7_days', label: 'Arriving in the next 7 days' },
  { value: 'custom', label: 'Staying between…' },
]

export const SORT_OPTIONS: readonly { readonly value: BookingSort; readonly label: string }[] = [
  { value: 'check_in_desc', label: 'Arrival, latest first' },
  { value: 'check_in_asc', label: 'Arrival, earliest first' },
  { value: 'booked_desc', label: 'Most recently booked' },
]

/** Whether anything narrows the list. Sorting reorders it and does not count. */
export function hasActiveFilters(filters: BookingFilterState): boolean {
  const datesActive =
    filters.dates !== 'any' &&
    !(filters.dates === 'custom' && filters.from === '' && filters.to === '')
  return filters.search.trim() !== '' || filters.status !== 'all' || datesActive
}

type Mutable<T> = { -readonly [K in keyof T]: T[K] }

/**
 * The API query for a filter state, with "today" taken in the hotel's own time zone.
 *
 * A custom range entered backwards is read the right way round rather than refused: someone
 * picking "the 12th to the 9th" means the nights between them.
 */
export function toListFilters(filters: BookingFilterState, today: string): BookingListFilters {
  const query: Mutable<BookingListFilters> = { sort: filters.sort }
  const text = filters.search.trim()
  if (text !== '') {
    query.q = text
  }
  if (filters.status !== 'all') {
    query.statuses = [filters.status]
  }

  switch (filters.dates) {
    case 'any':
      break
    case 'arriving_today':
      query.checkInFrom = today
      query.checkInTo = today
      break
    case 'departing_today':
      query.checkOutFrom = today
      query.checkOutTo = today
      break
    case 'staying_tonight':
      query.stayFrom = today
      query.stayTo = today
      break
    case 'arriving_next_7_days':
      query.checkInFrom = today
      query.checkInTo = shiftDate(today, 6)
      break
    case 'custom': {
      const reversed = filters.from !== '' && filters.to !== '' && filters.from > filters.to
      const from = reversed ? filters.to : filters.from
      const to = reversed ? filters.from : filters.to
      if (from !== '') {
        query.stayFrom = from
      }
      if (to !== '') {
        query.stayTo = to
      }
      break
    }
  }
  return query
}
