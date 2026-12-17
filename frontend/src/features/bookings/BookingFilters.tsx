import { useId } from 'react'
import { Search, X } from 'lucide-react'

import { Button } from '@/components/ui/Button'
import {
  DATE_PRESETS,
  EMPTY_FILTERS,
  hasActiveFilters,
  SORT_OPTIONS,
  type BookingFilterState,
  type DatePreset,
  type StatusFilter,
} from '@/features/bookings/filters'
import { BOOKING_STATUSES, statusPresentation } from '@/features/bookings/vocabulary'
import { formatCount } from '@/lib/format'
import type { BookingSort } from '@/types/booking'

import styles from './BookingFilters.module.css'

export interface BookingFiltersProps {
  readonly value: BookingFilterState
  readonly onChange: (next: BookingFilterState) => void
  /** Every booking matching the filters, across all pages, as the server counted it. */
  readonly matchCount: number | null
}

/**
 * The booking search bar: free text, status, dates and order, all answered by the server.
 *
 * `role="search"` gives the region a landmark, and the live count means a screen-reader user
 * learns the result without hunting for the table.
 */
export function BookingFilters({ value, onChange, matchCount }: BookingFiltersProps) {
  const searchId = useId()
  const statusId = useId()
  const datesId = useId()
  const fromId = useId()
  const toId = useId()
  const sortId = useId()
  const active = hasActiveFilters(value)

  return (
    // `role="search"` rather than the <search> element: React 18's JSX typings do not
    // declare it, and the role is what actually creates the landmark.
    <div role="search" className={styles.bar} aria-label="Search bookings">
      <div className={styles.controls}>
        <div className={styles.field}>
          <label className={styles.label} htmlFor={searchId}>
            Search
          </label>
          <div className={styles.searchWrap}>
            <Search className={styles.searchIcon} size={15} aria-hidden="true" />
            <input
              id={searchId}
              className={styles.input}
              type="search"
              inputMode="search"
              placeholder="Guest, email or confirmation number"
              value={value.search}
              maxLength={100}
              onChange={(event) => {
                onChange({ ...value, search: event.target.value })
              }}
            />
          </div>
        </div>

        <div className={styles.field}>
          <label className={styles.label} htmlFor={statusId}>
            Status
          </label>
          <select
            id={statusId}
            className={styles.select}
            value={value.status}
            onChange={(event) => {
              onChange({ ...value, status: event.target.value as StatusFilter })
            }}
          >
            <option value="all">All statuses</option>
            {BOOKING_STATUSES.map((status) => (
              <option key={status} value={status}>
                {statusPresentation(status).label}
              </option>
            ))}
          </select>
        </div>

        <div className={styles.field}>
          <label className={styles.label} htmlFor={datesId}>
            Dates
          </label>
          <select
            id={datesId}
            className={styles.select}
            value={value.dates}
            onChange={(event) => {
              onChange({ ...value, dates: event.target.value as DatePreset })
            }}
          >
            {DATE_PRESETS.map((preset) => (
              <option key={preset.value} value={preset.value}>
                {preset.label}
              </option>
            ))}
          </select>
        </div>

        {value.dates === 'custom' ? (
          <>
            <div className={styles.field}>
              <label className={styles.label} htmlFor={fromId}>
                From
              </label>
              <input
                id={fromId}
                className={styles.date}
                type="date"
                value={value.from}
                onChange={(event) => {
                  onChange({ ...value, from: event.target.value })
                }}
              />
            </div>
            <div className={styles.field}>
              <label className={styles.label} htmlFor={toId}>
                To
              </label>
              <input
                id={toId}
                className={styles.date}
                type="date"
                value={value.to}
                onChange={(event) => {
                  onChange({ ...value, to: event.target.value })
                }}
              />
            </div>
          </>
        ) : null}

        <div className={styles.field}>
          <label className={styles.label} htmlFor={sortId}>
            Sort by
          </label>
          <select
            id={sortId}
            className={styles.select}
            value={value.sort}
            onChange={(event) => {
              onChange({ ...value, sort: event.target.value as BookingSort })
            }}
          >
            {SORT_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </div>

        {active ? (
          <Button
            className={styles.clear}
            variant="ghost"
            size="sm"
            onClick={() => {
              onChange({ ...EMPTY_FILTERS, sort: value.sort })
            }}
          >
            <X size={14} aria-hidden="true" />
            Clear filters
          </Button>
        ) : null}
      </div>

      {/*
       * `role="status"` so a change in the count is announced rather than only shown, and
       * `aria-live="polite"` so it waits for a pause instead of interrupting someone typing.
       */}
      <p className={styles.scope} role="status" aria-live="polite">
        {matchCount === null
          ? 'Searching…'
          : active
            ? `${formatCount(matchCount)} ${matchCount === 1 ? 'booking matches' : 'bookings match'}.`
            : `${formatCount(matchCount)} ${matchCount === 1 ? 'booking' : 'bookings'} in total.`}
      </p>
    </div>
  )
}
