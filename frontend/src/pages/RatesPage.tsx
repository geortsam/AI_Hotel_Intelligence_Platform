import { useEffect, useMemo, useState, type ReactNode } from 'react'
import { AlertTriangle, Building2, ChevronLeft, ChevronRight, Lightbulb, WifiOff } from 'lucide-react'

import { Button } from '@/components/ui/Button'
import { PageContainer } from '@/components/ui/PageContainer'
import { SectionHeader } from '@/components/ui/SectionHeader'
import { Skeleton } from '@/components/ui/Skeleton'
import { shiftDate, todayInZone } from '@/features/dashboard/period'
import { StateMessage } from '@/features/dashboard/StateMessage'
import { RateChangeForm } from '@/features/rates/RateChangeForm'
import { RateGrid } from '@/features/rates/RateGrid'
import { SuggestionList } from '@/features/rates/SuggestionList'
import { useRates } from '@/features/rates/useRates'
import { formatDate, formatDayAndMonth, formatMoney } from '@/lib/format'
import { ApiError } from '@/services/api/ApiError'
import { describeFailure } from '@/services/api/failures'
import { useHotelContext } from '@/session/HotelProvider'
import type { RoomTypeRateCalendar } from '@/types/rate'

import styles from './RatesPage.module.css'

/** The window the page shows: two weeks, the span a revenue manager reviews at a glance. */
export const WINDOW_NIGHTS = 14

const LOAD_FAILURE_COPY = {
  notFound: {
    title: 'Hotel not available',
    detail: 'This property could not be found, or your access to it has been removed.',
    canRetry: false,
  },
  serverFault: {
    title: 'Rates are temporarily unavailable',
    detail: 'The rate calendar could not be loaded. Nothing has been changed by this.',
    canRetry: true,
  },
} as const

const CHANGE_FAILURE_COPY = {
  forbidden: {
    title: 'Nothing was changed',
    detail:
      'Only a manager or owner of this property can change its rates. Staff can read the calendar and the suggestions.',
    canRetry: false,
  },
  notFound: {
    title: 'Nothing was changed',
    detail: 'That room type could not be found at this property any more.',
    canRetry: false,
  },
  conflict: {
    title: 'Nothing was changed',
    detail: 'The rates could not be saved as asked. Reload the calendar and try again.',
    canRetry: false,
  },
  serverFault: {
    title: 'Nothing was changed',
    detail: 'The rates could not be saved. Nothing was written, so it can be tried again.',
    canRetry: true,
  },
} as const

/**
 * Rates: the rate calendar, the change form and the demand suggestions, for one property.
 *
 * ## What a guest is charged comes from here
 *
 * A booking prices each night from this calendar when it is made: a night set here costs what
 * it is set to, and a night left alone costs the room type's base price. Changing a rate never
 * reprices a booking already made -- its nights keep the rates they were sold at.
 *
 * ## Suggestions are advice
 *
 * The suggestion list is computed from on-the-books occupancy by five plain rules (named in
 * each suggestion's reason), not by a model. It changes nothing on its own; "Apply" sets the
 * one night it names.
 */
/** A room type's name for a sentence, or its code when the calendar does not hold it. */
function roomTypeName(types: readonly RoomTypeRateCalendar[], code: string): string {
  return types.find((type) => type.room_type_code === code)?.room_type_name ?? code
}

export function RatesPage() {
  const hotelContext = useHotelContext()
  const hotel = hotelContext.selected
  const timeZone = hotel?.timezone ?? 'UTC'
  const today = useMemo(() => todayInZone(timeZone), [timeZone])
  // Fortnights from today, not a date: the window follows the property's today -- which is not
  // known until the property is -- instead of holding a day read before it was.
  const [offset, setOffset] = useState(0)
  const start = shiftDate(today, offset * WINDOW_NIGHTS)
  const end = shiftDate(start, WINDOW_NIGHTS - 1)
  const rates = useRates(hotel?.public_id ?? null, start, end)

  // A different property starts again from its own today.
  useEffect(() => {
    setOffset(0)
    rates.dismiss()
    // `dismiss` is stable; the property is what this follows.
  }, [hotel?.public_id])

  if (hotelContext.status === 'empty') {
    return (
      <Frame>
        <StateMessage
          level={2}
          icon={Building2}
          tone="status"
          title="No hotel is linked to your account"
          detail="Rates are set per property, and this account is not yet a member of one."
        />
      </Frame>
    )
  }

  if (hotelContext.status === 'error') {
    return (
      <Frame>
        <StateMessage
          level={2}
          icon={WifiOff}
          tone="alert"
          title="Could not load your hotels"
          detail="The list of properties you have access to could not be retrieved. Check your connection and try again."
          onRetry={hotelContext.retry}
        />
      </Frame>
    )
  }

  const loadFailure = rates.error === null ? null : describeFailure(rates.error, LOAD_FAILURE_COPY)
  const changeFailure =
    rates.notice?.tone === 'failure' && rates.notice.error !== null
      ? describeFailure(rates.notice.error, CHANGE_FAILURE_COPY)
      : null

  return (
    <Frame>
      <div className={styles.navigator} role="group" aria-label="Nights shown">
        <Button
          variant="secondary"
          size="sm"
          disabled={offset === 0}
          aria-label="Previous two weeks"
          onClick={() => setOffset((current) => Math.max(0, current - 1))}
        >
          <ChevronLeft size={16} aria-hidden="true" />
        </Button>
        <p className={styles.range} aria-live="polite">
          {formatDayAndMonth(start)} – {formatDate(end)}
        </p>
        <Button
          variant="secondary"
          size="sm"
          aria-label="Next two weeks"
          onClick={() => setOffset((current) => current + 1)}
        >
          <ChevronRight size={16} aria-hidden="true" />
        </Button>
        {offset === 0 ? null : (
          <Button variant="ghost" size="sm" onClick={() => setOffset(0)}>
            Today
          </Button>
        )}
      </div>

      {rates.notice?.tone === 'success' ? (
        <p className={styles.success} role="status">
          Saved. {rates.notice.text}
        </p>
      ) : null}

      {changeFailure ? (
        <div className={styles.failure} role="alert">
          <AlertTriangle size={16} aria-hidden="true" />
          <div>
            <p className={styles.failureTitle}>{changeFailure.title}</p>
            <p className={styles.failureDetail}>{changeFailure.detail}</p>
          </div>
        </div>
      ) : null}

      {loadFailure ? (
        <StateMessage
          level={2}
          icon={rates.error?.code === ApiError.NETWORK_CODE ? WifiOff : AlertTriangle}
          tone="alert"
          title={loadFailure.title}
          detail={loadFailure.detail}
          {...(loadFailure.canRetry ? { onRetry: rates.reload } : {})}
        />
      ) : rates.calendar === null || rates.suggestions === null ? (
        <div className={styles.loading} role="status" aria-busy="true">
          <Skeleton height="12rem" label="Loading the rate calendar" />
        </div>
      ) : rates.calendar.room_types.length === 0 ? (
        <StateMessage
          level={2}
          icon={Building2}
          tone="status"
          title="No room types yet"
          detail="Rates are set per room type. Add the property's room types and rooms first; each starts at its base price."
        />
      ) : (
        <>
          <section className={styles.block} aria-labelledby="rates-calendar">
            <h2 className={styles.blockTitle} id="rates-calendar">
              Rate calendar
            </h2>
            <RateGrid calendar={rates.calendar} today={today} />
            <p className={styles.blockNote}>
              New bookings are priced night by night from this calendar. Bookings already made
              keep the rates they were sold at. Underlined nights are set here; the rest are the
              room type&rsquo;s base price.
            </p>
          </section>

          <section className={styles.block} aria-labelledby="rates-suggestions">
            <h2 className={styles.blockTitle} id="rates-suggestions">
              Suggestions
            </h2>
            {rates.suggestions.suggestions.length === 0 ? (
              <p className={styles.empty}>
                <Lightbulb size={16} aria-hidden="true" />
                No suggestions for these nights: every rate already answers what is on the books.
              </p>
            ) : (
              <SuggestionList
                suggestions={rates.suggestions.suggestions}
                roomTypes={rates.calendar.room_types}
                busy={rates.saving}
                onApply={(suggestion) => {
                  void rates.change(
                    {
                      room_type_code: suggestion.room_type_code,
                      date_from: suggestion.stay_date,
                      date_to: suggestion.stay_date,
                      rate: suggestion.suggested_rate,
                    },
                    // Named as the form names its change: three room types share these nights.
                    `${roomTypeName(rates.calendar?.room_types ?? [], suggestion.room_type_code)}: ` +
                      `${formatDate(suggestion.stay_date)} set to ${formatMoney(suggestion.suggested_rate, suggestion.currency)}.`,
                  )
                }}
              />
            )}
            <p className={styles.blockNote}>
              Suggestions come from five plain occupancy rules on what is already booked &mdash;
              nearly sold out, strong demand, a weekend half booked, slow pickup and last
              minute &mdash; and stay within 70% to 150% of the base price. They are advice;
              nothing changes until one is applied.
            </p>
          </section>

          <section className={styles.block} aria-labelledby="rates-change">
            <h2 className={styles.blockTitle} id="rates-change">
              Change rates
            </h2>
            <p className={styles.blockNote}>
              Set a rate for a range of nights, or only some nights of the week; or return them
              to the base price. Managers and owners can change rates.
            </p>
            <RateChangeForm
              roomTypes={rates.calendar.room_types}
              firstDate={start}
              busy={rates.saving}
              onSubmit={rates.change}
            />
          </section>
        </>
      )}
    </Frame>
  )
}

/** The page heading, shared by every state so the frame never jumps. */
function Frame({ children }: { children: ReactNode }) {
  return (
    <PageContainer>
      <SectionHeader
        as="h1"
        title="Rates"
        description="The nightly rate for every room type and night, the suggestions on-the-books demand makes, and the changes you make to them."
      />
      <div className={styles.page}>{children}</div>
    </PageContainer>
  )
}
