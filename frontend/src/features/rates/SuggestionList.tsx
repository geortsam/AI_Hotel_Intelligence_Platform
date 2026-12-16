import { ArrowDownRight, ArrowUpRight } from 'lucide-react'

import { Button } from '@/components/ui/Button'
import { formatRatioAsPercent } from '@/features/dashboard/format'
import { formatCount, formatDate, formatMoney } from '@/lib/format'
import type { RateSuggestion, RoomTypeRateCalendar } from '@/types/rate'

import { weekdayOf } from './RateGrid'
import styles from './SuggestionList.module.css'

export interface SuggestionListProps {
  readonly suggestions: readonly RateSuggestion[]
  readonly roomTypes: readonly RoomTypeRateCalendar[]
  readonly busy: boolean
  readonly onApply: (suggestion: RateSuggestion) => void
}

/**
 * Rate suggestions as a work list: the night, what it costs now, what the rule suggests and
 * why, and one button that sets that night to the suggested rate. Nothing changes until the
 * button is pressed -- a suggestion is advice, and the rate calendar is the manager's.
 */
export function SuggestionList({ suggestions, roomTypes, busy, onApply }: SuggestionListProps) {
  const nameOf = (code: string) =>
    roomTypes.find((type) => type.room_type_code === code)?.room_type_name ?? code

  return (
    <ul className={styles.list}>
      {suggestions.map((suggestion) => {
        const raise = suggestion.direction === 'raise'
        const Arrow = raise ? ArrowUpRight : ArrowDownRight
        const name = nameOf(suggestion.room_type_code)
        return (
          <li key={`${suggestion.room_type_code}-${suggestion.stay_date}`} className={styles.item}>
            <div className={styles.when}>
              <span className={styles.night}>
                {weekdayOf(suggestion.stay_date)} {formatDate(suggestion.stay_date)}
              </span>
              <span className={styles.type}>{name}</span>
            </div>
            <div className={styles.change}>
              <span className={styles.from}>
                {formatMoney(suggestion.current_rate, suggestion.currency)}
              </span>
              <Arrow
                size={16}
                aria-hidden="true"
                className={raise ? styles.up : styles.down}
              />
              <span className={styles.to}>
                {formatMoney(suggestion.suggested_rate, suggestion.currency)}
              </span>
              <span className={styles.srOnly}>
                {raise ? 'suggested rise' : 'suggested cut'}
              </span>
            </div>
            <p className={styles.reason}>
              {suggestion.reason}{' '}
              <span className={styles.sold}>
                {formatCount(suggestion.rooms_sold)} of {formatCount(suggestion.rooms_total)} sold
                {` (${formatRatioAsPercent(suggestion.occupancy)})`}.
              </span>
            </p>
            <Button
              variant="secondary"
              size="sm"
              disabled={busy}
              aria-label={`Apply ${formatMoney(suggestion.suggested_rate, suggestion.currency)} to ${name} on ${formatDate(suggestion.stay_date)}`}
              onClick={() => onApply(suggestion)}
            >
              Apply
            </Button>
          </li>
        )
      })}
    </ul>
  )
}
