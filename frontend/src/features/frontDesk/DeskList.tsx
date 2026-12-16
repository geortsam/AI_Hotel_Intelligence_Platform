import { Link } from 'react-router-dom'

import { Button } from '@/components/ui/Button'
import { BookingStatusBadge } from '@/features/bookings/BookingStatusBadge'
import { formatCount, formatDate, nightsBetween } from '@/lib/format'
import { bookingPath } from '@/router/routes'
import type { Booking, BookingStatus } from '@/types/booking'

import styles from './DeskList.module.css'

export interface DeskAction {
  readonly label: string
  readonly target: BookingStatus
}

export interface DeskListProps {
  /** The visible heading; also names the list for assistive technology. */
  readonly title: string
  readonly headingId: string
  readonly bookings: readonly Booking[]
  /** The server's count. Larger than the rows only when a list passes one page. */
  readonly total: number
  readonly emptyText: string
  /** The one move this list offers for a booking, if any -- decided per booking. */
  readonly actionFor: (booking: Booking) => DeskAction | null
  readonly acting: string | null
  readonly onAct: (booking: Booking, target: BookingStatus) => void
}

function roomsOf(booking: Booking): string {
  const numbers = booking.rooms.map((room) => room.room_number)
  return numbers.length === 0 ? 'No room assigned' : numbers.join(', ')
}

function partyOf(booking: Booking): string {
  const adults = `${formatCount(booking.adults)} ${booking.adults === 1 ? 'adult' : 'adults'}`
  if (booking.children === 0) {
    return adults
  }
  return `${adults}, ${formatCount(booking.children)} ${booking.children === 1 ? 'child' : 'children'}`
}

/** One of the desk's lists: who, which room, how long, where they are -- and the next step. */
export function DeskList({
  title,
  headingId,
  bookings,
  total,
  emptyText,
  actionFor,
  acting,
  onAct,
}: DeskListProps) {
  return (
    <section className={styles.list} aria-labelledby={headingId}>
      <div className={styles.header}>
        <h2 className={styles.title} id={headingId}>
          {title}
        </h2>
        <span className={styles.count}>{formatCount(total)}</span>
      </div>

      {bookings.length === 0 ? (
        <p className={styles.empty}>{emptyText}</p>
      ) : (
        <ul className={styles.rows}>
          {bookings.map((booking) => {
            const action = actionFor(booking)
            const nights = nightsBetween(booking.check_in_date, booking.check_out_date)
            return (
              <li key={booking.public_id} className={styles.row}>
                <div className={styles.who}>
                  <Link className={styles.name} to={bookingPath(booking.public_id)}>
                    {booking.guest_name}
                  </Link>
                  <span className={styles.meta}>
                    <span className={styles.reference}>{booking.reference}</span>
                    <span aria-hidden="true"> · </span>
                    {partyOf(booking)}
                  </span>
                </div>
                <div className={styles.stay}>
                  <span className={styles.rooms}>
                    {booking.rooms.length === 1 ? 'Room' : 'Rooms'} {roomsOf(booking)}
                  </span>
                  <span className={styles.meta}>
                    {formatDate(booking.check_in_date)} &ndash; {formatDate(booking.check_out_date)}
                    {nights === null ? null : (
                      <>
                        <span aria-hidden="true"> · </span>
                        {formatCount(nights)} {nights === 1 ? 'night' : 'nights'}
                      </>
                    )}
                  </span>
                </div>
                <div className={styles.end}>
                  <BookingStatusBadge status={booking.status} />
                  {action === null ? null : (
                    <Button
                      variant="primary"
                      size="sm"
                      disabled={acting !== null}
                      aria-label={`${action.label}: ${booking.guest_name}, ${booking.reference}`}
                      onClick={() => {
                        onAct(booking, action.target)
                      }}
                    >
                      {acting === booking.public_id ? 'Saving…' : action.label}
                    </Button>
                  )}
                </div>
              </li>
            )
          })}
        </ul>
      )}

      {total > bookings.length ? (
        <p className={styles.more}>
          Showing the first {formatCount(bookings.length)} of {formatCount(total)}. The bookings
          list has them all.
        </p>
      ) : null}
    </section>
  )
}
