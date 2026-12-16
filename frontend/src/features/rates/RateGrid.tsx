import { formatDayAndMonth, formatMoney } from '@/lib/format'
import type { RateCalendar } from '@/types/rate'

import styles from './RateGrid.module.css'

/** `Mon`, `Tue`, ... for a calendar date, read in UTC so no zone can move the day. */
export function weekdayOf(isoDate: string, locale = 'en-GB'): string {
  const [year, month, day] = isoDate.split('-').map(Number) as [number, number, number]
  return new Intl.DateTimeFormat(locale, { weekday: 'short', timeZone: 'UTC' }).format(
    new Date(Date.UTC(year, month - 1, day)),
  )
}

function isWeekend(isoDate: string): boolean {
  const [year, month, day] = isoDate.split('-').map(Number) as [number, number, number]
  const weekday = new Date(Date.UTC(year, month - 1, day)).getUTCDay()
  return weekday === 5 || weekday === 6
}

export interface RateGridProps {
  readonly calendar: RateCalendar
  readonly today: string
}

/**
 * The calendar as a table: a row per room type, a column per night. A night the calendar sets
 * is drawn as set -- and says so in words for assistive technology -- while a night that falls
 * back to the base price is drawn quietly.
 */
export function RateGrid({ calendar, today }: RateGridProps) {
  const dates = calendar.room_types[0]?.days.map((day) => day.stay_date) ?? []
  return (
    <div className={styles.wrap} tabIndex={0} role="region" aria-labelledby="rates-grid-caption">
      <table className={styles.table}>
        <caption id="rates-grid-caption" className={styles.caption}>
          Nightly rates from {formatDayAndMonth(calendar.date_from)} to{' '}
          {formatDayAndMonth(calendar.date_to)}. Highlighted nights are set on the calendar; the
          others are the room type&rsquo;s base price.
        </caption>
        <thead>
          <tr>
            <th scope="col" className={styles.corner}>
              Room type
            </th>
            {dates.map((date) => (
              <th
                key={date}
                scope="col"
                className={`${styles.day} ${isWeekend(date) ? styles.weekend : ''} ${date === today ? styles.today : ''}`}
              >
                <span className={styles.weekday}>{weekdayOf(date)}</span>
                <span className={styles.date}>{formatDayAndMonth(date)}</span>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {calendar.room_types.map((type) => (
            <tr key={type.room_type_code}>
              <th scope="row" className={styles.type}>
                <span className={styles.typeName}>{type.room_type_name}</span>
                <span className={styles.base}>
                  base {formatMoney(type.base_price, type.currency)}
                </span>
              </th>
              {type.days.map((day) => (
                <td
                  key={day.stay_date}
                  className={`${styles.rate} ${day.is_override ? styles.set : ''} ${isWeekend(day.stay_date) ? styles.weekend : ''}`}
                >
                  {formatMoney(day.rate, type.currency)}
                  {day.is_override ? <span className={styles.srOnly}> (set)</span> : null}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
