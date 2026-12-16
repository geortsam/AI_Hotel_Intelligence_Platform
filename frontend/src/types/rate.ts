import type { DecimalString } from '@/types/analytics'

/**
 * The rate calendar (Stage MR): what one room type sells for, night by night.
 *
 * Every amount is a `Decimal` on the wire, so a string here, formatted for display and never
 * used in arithmetic -- the server prices bookings, quotes stays and makes suggestions.
 */

/** One night of one room type. */
export interface RateCalendarDay {
  /** `YYYY-MM-DD`, the property's own calendar. */
  readonly stay_date: string
  /** The rate a booking made now would be priced at for this night. */
  readonly rate: DecimalString
  /** `true` when the calendar sets this night; `false` when it falls back to the base price. */
  readonly is_override: boolean
}

export interface RoomTypeRateCalendar {
  readonly room_type_code: string
  readonly room_type_name: string
  readonly currency: string
  readonly base_price: DecimalString
  readonly days: readonly RateCalendarDay[]
}

export interface RateCalendar {
  readonly hotel_public_id: string
  readonly date_from: string
  readonly date_to: string
  readonly room_types: readonly RoomTypeRateCalendar[]
}

/**
 * `POST /hotels/{h}/rates/updates`: set, or clear, one room type's rate over a range of nights.
 *
 * `rate: null` clears the range back to the base price. `weekdays` narrows the range to some
 * days of the week, Monday = 0 to Sunday = 6; omitted, every night in the range changes.
 */
export interface RateCalendarUpdate {
  readonly room_type_code: string
  readonly date_from: string
  readonly date_to: string
  readonly rate: DecimalString | null
  readonly weekdays?: readonly number[]
}

export type SuggestionDirection = 'raise' | 'lower'

/** One night the demand rules would price differently. A suggestion changes nothing by itself. */
export interface RateSuggestion {
  readonly room_type_code: string
  readonly stay_date: string
  readonly currency: string
  readonly current_rate: DecimalString
  readonly suggested_rate: DecimalString
  readonly direction: SuggestionDirection
  readonly rooms_sold: number
  readonly rooms_total: number
  /** A fraction, 0..1, as a decimal string. */
  readonly occupancy: DecimalString
  /** One sentence naming the rule that fired, in the server's words. */
  readonly reason: string
}

export interface RateSuggestions {
  readonly hotel_public_id: string
  readonly date_from: string
  readonly date_to: string
  readonly suggestions: readonly RateSuggestion[]
}
