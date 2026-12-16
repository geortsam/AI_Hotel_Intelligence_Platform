import type { Booking } from '@/types/booking'

/**
 * The names the allocations carry that are not the booker's, or null when there are none --
 * a parent booking for a family, a company for its staff.
 */
export function otherOccupants(booking: Booking): string | null {
  const names = booking.rooms
    .map((room) => room.guest_name?.trim() ?? '')
    .filter((name) => name !== '' && name !== booking.guest_name)
  return names.length === 0 ? null : [...new Set(names)].join(', ')
}
