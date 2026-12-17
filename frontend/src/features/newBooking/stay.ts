import { shiftDate } from '@/features/dashboard/period'
import type { AvailableRoomType } from '@/types/availability'
import type { BookingCreateRequest, BookingSource, BookingStatus } from '@/types/booking'

/** One room picked for the stay, with who sleeps in it. */
export interface PickedRoom {
  readonly roomNumber: string
  readonly roomTypeCode: string
  readonly adults: number
  readonly children: number
}

export type GuestChoice =
  | { readonly kind: 'existing'; readonly publicId: string; readonly name: string }
  | {
      readonly kind: 'new'
      readonly firstName: string
      readonly lastName: string
      readonly email: string
      readonly phone: string
    }

export interface BookingDetails {
  readonly status: Extract<BookingStatus, 'pending' | 'confirmed'>
  readonly source: BookingSource
  readonly channelReference: string
  readonly specialRequests: string
}

const ISO_DATE = /^(\d{4})-(\d{2})-(\d{2})$/

/**
 * Whether *value* is a real calendar date written `YYYY-MM-DD`. A date field being typed in
 * holds an empty or partial value for a moment, and `2027-02-30` is not a day.
 */
export function isIsoDate(value: string): boolean {
  const match = ISO_DATE.exec(value)
  if (match === null) {
    return false
  }
  const [year, month, day] = [Number(match[1]), Number(match[2]), Number(match[3])]
  const date = new Date(Date.UTC(year, month - 1, day))
  return (
    date.getUTCFullYear() === year && date.getUTCMonth() === month - 1 && date.getUTCDate() === day
  )
}

/** Every night of `[checkIn, checkOut)`, in order. Empty when the range is not a stay. */
export function nightsOf(checkIn: string, checkOut: string): string[] {
  if (!isIsoDate(checkIn) || !isIsoDate(checkOut)) {
    return []
  }
  const nights: string[] = []
  let night = checkIn
  // Bounded by the server's own limit on a stay, so a mistyped year cannot loop for long.
  while (night < checkOut && nights.length < 366) {
    nights.push(night)
    night = shiftDate(night, 1)
  }
  return nights
}

/**
 * The request `POST /bookings` takes for this stay: every picked room with every night of the
 * stay and no price -- the server prices the nights from the rate calendar.
 */
export function bookingRequest(
  guestPublicId: string,
  checkIn: string,
  checkOut: string,
  rooms: readonly PickedRoom[],
  details: BookingDetails,
): BookingCreateRequest {
  const nights = nightsOf(checkIn, checkOut).map((stay_date) => ({ stay_date }))
  const channel = details.channelReference.trim()
  const requests = details.specialRequests.trim()
  return {
    guest_public_id: guestPublicId,
    check_in_date: checkIn,
    check_out_date: checkOut,
    status: details.status,
    source: details.source,
    adults: rooms.reduce((sum, room) => sum + room.adults, 0),
    children: rooms.reduce((sum, room) => sum + room.children, 0),
    ...(channel === '' ? {} : { channel_reference: channel }),
    ...(requests === '' ? {} : { special_requests: requests }),
    rooms: rooms.map((room) => ({
      room_number: room.roomNumber,
      adults: room.adults,
      children: room.children,
      nights,
    })),
  }
}

/** The quoted price of one picked room, from the availability answer it was picked from. */
export function quoteFor(
  room: PickedRoom,
  types: readonly AvailableRoomType[],
): { readonly total: string; readonly currency: string } | null {
  const type = types.find((candidate) => candidate.code === room.roomTypeCode)
  return type === undefined ? null : { total: type.stay_total, currency: type.currency }
}
