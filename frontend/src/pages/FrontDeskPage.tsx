import { useEffect, useMemo, type ReactNode } from 'react'
import { AlertTriangle, Building2, CalendarPlus, WifiOff } from 'lucide-react'

import { LinkButton } from '@/components/ui/LinkButton'
import { PageContainer } from '@/components/ui/PageContainer'
import { SectionHeader } from '@/components/ui/SectionHeader'
import { Skeleton } from '@/components/ui/Skeleton'
import { todayInZone } from '@/features/dashboard/period'
import { StateMessage } from '@/features/dashboard/StateMessage'
import { DeskList, type DeskAction } from '@/features/frontDesk/DeskList'
import { useFrontDesk } from '@/features/frontDesk/useFrontDesk'
import { formatDate } from '@/lib/format'
import { ROUTES } from '@/router/routes'
import { ApiError } from '@/services/api/ApiError'
import { describeFailure } from '@/services/api/failures'
import { useHotelContext } from '@/session/HotelProvider'
import type { Booking, BookingStatus } from '@/types/booking'

import styles from './FrontDeskPage.module.css'

const LOAD_FAILURE_COPY = {
  notFound: {
    title: 'Hotel not available',
    detail: 'This property could not be found, or your access to it has been removed.',
    canRetry: false,
  },
  serverFault: {
    title: 'The front desk is temporarily unavailable',
    detail: "Today's lists could not be loaded. Nothing has been changed by this.",
    canRetry: true,
  },
} as const

const MOVE_FAILURE_COPY = {
  forbidden: {
    title: 'Nothing was changed',
    detail:
      'Checking guests in and out needs the staff role on this property, which this account does not have.',
    canRetry: false,
  },
  conflict: {
    title: 'Nothing was changed',
    detail:
      'The booking could not make that move. It may have changed since this list was loaded, or its room is now held by another stay or out of service. The lists have the current state; the booking has the details.',
    canRetry: false,
  },
  notFound: {
    title: 'Nothing was changed',
    detail: 'That booking could not be found at this property any more.',
    canRetry: false,
  },
  serverFault: {
    title: 'Nothing was changed',
    detail: 'The status could not be saved. Nothing was written, so it can be tried again.',
    canRetry: true,
  },
} as const

const DONE: Partial<Record<BookingStatus, string>> = {
  checked_in: 'checked in',
  checked_out: 'checked out',
  confirmed: 'confirmed',
}

/** An arrival is confirmed if it is still pending, then checked in. */
function arrivalAction(booking: Booking): DeskAction | null {
  if (booking.status === 'pending') {
    return { label: 'Confirm', target: 'confirmed' }
  }
  if (booking.status === 'confirmed') {
    return { label: 'Check in', target: 'checked_in' }
  }
  return null
}

function departureAction(booking: Booking): DeskAction | null {
  return booking.status === 'checked_in' ? { label: 'Check out', target: 'checked_out' } : null
}

/**
 * Front desk: today's arrivals, departures and in-house guests, with check-in and check-out.
 *
 * ## Today is the property's today
 *
 * The day is read in the hotel's own time zone, as every dated screen here reads it: at 01:00
 * in Athens the desk shows Athens's day, whatever the browser's clock says.
 *
 * ## The server decides every move
 *
 * The buttons offer only the next ordinary step -- confirm, check in, check out -- and the
 * server judges it under the booking's row lock. A guest leaving before their check-out day
 * is an early departure, which reprices the stay; that is done from the booking itself, so
 * the in-house list offers no button for it.
 */
export function FrontDeskPage() {
  const hotelContext = useHotelContext()
  const hotel = hotelContext.selected
  const timeZone = hotel?.timezone ?? 'UTC'
  const today = useMemo(() => todayInZone(timeZone), [timeZone])
  const desk = useFrontDesk(hotel?.public_id ?? null, today)

  useEffect(() => {
    desk.dismiss()
    // `dismiss` is stable; switching property is what clears a banner about another hotel.
  }, [hotel?.public_id])

  if (hotelContext.status === 'empty') {
    return (
      <Frame today={null}>
        <StateMessage
          level={2}
          icon={Building2}
          tone="status"
          title="No hotel is linked to your account"
          detail="The front desk works per property, and this account is not yet a member of one. An owner or manager can add you to a hotel from its member list."
        />
      </Frame>
    )
  }

  if (hotelContext.status === 'error') {
    return (
      <Frame today={null}>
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

  const loadFailure = desk.error === null ? null : describeFailure(desk.error, LOAD_FAILURE_COPY)
  const moveFailure =
    desk.notice?.tone === 'failure' && desk.notice.error !== null
      ? describeFailure(desk.notice.error, MOVE_FAILURE_COPY)
      : null

  const inHouseAction = (booking: Booking): DeskAction | null =>
    booking.status === 'checked_in' && booking.check_out_date <= today
      ? { label: 'Check out', target: 'checked_out' }
      : null

  return (
    <Frame today={today}>
      {desk.notice?.tone === 'success' ? (
        <p className={styles.success} role="status">
          {desk.notice.bookingReference} {DONE[desk.notice.target] ?? 'updated'}.
        </p>
      ) : null}

      {moveFailure ? (
        <div className={styles.failure} role="alert">
          <AlertTriangle size={16} aria-hidden="true" />
          <div>
            <p className={styles.failureTitle}>{moveFailure.title}</p>
            <p className={styles.failureDetail}>{moveFailure.detail}</p>
          </div>
        </div>
      ) : null}

      {loadFailure ? (
        <StateMessage
          level={2}
          icon={desk.error?.code === ApiError.NETWORK_CODE ? WifiOff : AlertTriangle}
          tone="alert"
          title={loadFailure.title}
          detail={loadFailure.detail}
          {...(loadFailure.canRetry ? { onRetry: desk.reload } : {})}
        />
      ) : desk.status === 'loading' || desk.status === 'idle' ? (
        <div className={styles.loading} role="status" aria-busy="true">
          <Skeleton height="14rem" label="Loading today's arrivals and departures" />
        </div>
      ) : (
        <div className={styles.lists}>
          <DeskList
            title="Arrivals"
            headingId="desk-arrivals"
            bookings={desk.lists.arrivals.bookings}
            total={desk.lists.arrivals.total}
            emptyText="No one is due to arrive today."
            actionFor={arrivalAction}
            acting={desk.acting}
            onAct={(booking, target) => {
              void desk.move(booking, target)
            }}
          />
          <DeskList
            title="Departures"
            headingId="desk-departures"
            bookings={desk.lists.departures.bookings}
            total={desk.lists.departures.total}
            emptyText="No one is due to leave today."
            actionFor={departureAction}
            acting={desk.acting}
            onAct={(booking, target) => {
              void desk.move(booking, target)
            }}
          />
          <DeskList
            title="In house"
            headingId="desk-in-house"
            bookings={desk.lists.inHouse.bookings}
            total={desk.lists.inHouse.total}
            emptyText="No guest is checked in right now."
            actionFor={inHouseAction}
            acting={desk.acting}
            onAct={(booking, target) => {
              void desk.move(booking, target)
            }}
          />
        </div>
      )}
    </Frame>
  )
}

/** The page heading, shared by every state so the frame never jumps. */
function Frame({ today, children }: { today: string | null; children: ReactNode }) {
  return (
    <PageContainer>
      <SectionHeader
        as="h1"
        title="Front desk"
        description={
          today === null
            ? "Today's arrivals, departures and guests in house."
            : `${formatDate(today)} — today's arrivals, departures and guests in house, in this property's own time zone.`
        }
        actions={
          <LinkButton to={ROUTES.newBooking} variant="primary" size="sm">
            <CalendarPlus size={16} aria-hidden="true" />
            New booking
          </LinkButton>
        }
      />
      <div className={styles.page}>{children}</div>
    </PageContainer>
  )
}
