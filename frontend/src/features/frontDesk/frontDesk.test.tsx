import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { frontDeskQueries } from '@/features/frontDesk/useFrontDesk'
import { FrontDeskPage } from '@/pages/FrontDeskPage'
import { ROUTES } from '@/router/routes'
import { expectNoAxeViolations } from '@/test/axe'
import {
  clearStoredToken,
  hotelPage,
  installFetchStub,
  renderWithAuth,
  seedStoredToken,
  TEST_HOTEL,
  TEST_USER,
  type FetchStub,
} from '@/test/harness'
import type { Booking } from '@/types/booking'

/**
 * The front desk (Stage MR): today's arrivals, departures and in-house guests, and the moves
 * the desk makes -- confirm, check in, check out.
 *
 * Mocked at `fetch`, so what is pinned is the three list queries the server answers, the PATCH
 * each button sends, and that "today" is the hotel's day, not the browser's.
 */

// 22:30 UTC on 20 September is already 21 September in Athens (UTC+3): the desk's day.
const NOW = new Date('2026-09-20T22:30:00Z')
const TODAY = '2026-09-21'

function booking(overrides: Partial<Booking> = {}): Booking {
  return {
    hotel_public_id: TEST_HOTEL.public_id,
    public_id: 'e5b72bf8-11a1-456b-9755-5a5ac5219782',
    guest_public_id: '98c235eb-5ae6-4c75-a743-836e1a2b38da',
    guest_name: 'Elena Papadakis',
    reference: 'MH-00162',
    check_in_date: TODAY,
    check_out_date: '2026-09-23',
    status: 'confirmed',
    adults: 2,
    children: 0,
    source: 'phone',
    channel_reference: null,
    total_amount: '240.00',
    currency: 'EUR',
    special_requests: null,
    cancelled_at: null,
    cancellation_reason: null,
    booked_at: '2026-09-10T00:47:24+03:00',
    created_at: '2026-09-10T00:47:24+03:00',
    updated_at: '2026-09-10T00:47:24+03:00',
    rooms: [
      {
        room_number: '104',
        room_type_code: 'STD',
        adults: 2,
        children: 0,
        guest_name: null,
        nights: 2,
        nightly_rates: [],
      },
    ],
    ...overrides,
  }
}

const ARRIVING = booking()
const PENDING = booking({
  public_id: '0c7d6a9e-1f2b-4c3d-8e9f-a0b1c2d3e4f5',
  guest_name: 'Marcus Lindqvist',
  reference: 'MH-00170',
  status: 'pending',
  rooms: [],
})
const LEAVING = booking({
  public_id: '5a6b7c8d-9e0f-4a1b-8c2d-3e4f5a6b7c8d',
  guest_name: 'Aiko Tanaka',
  reference: 'MH-00150',
  check_in_date: '2026-09-18',
  check_out_date: TODAY,
  status: 'checked_in',
  adults: 1,
  children: 1,
})
const STAYING = booking({
  public_id: '9f8e7d6c-5b4a-4392-8170-6f5e4d3c2b1a',
  guest_name: 'Sofia Rossi',
  reference: 'MH-00140',
  check_in_date: '2026-09-19',
  check_out_date: '2026-09-25',
  status: 'checked_in',
})

function page(items: readonly Booking[], total = items.length) {
  return { items, total, page: 1, page_size: 100, pages: total === 0 ? 0 : 1 }
}

let fetchStub: FetchStub

/** Answer each of the three lists by the query it carries, as the server would. */
function stubLists(lists: { arrivals?: Booking[]; departures?: Booking[]; inHouse?: Booking[] }) {
  fetchStub.on('GET', '/bookings?', ({ url }) => {
    const query = new URL(url, 'http://localhost').searchParams
    if (query.get('check_in_from') !== null) {
      return { body: page(lists.arrivals ?? []) }
    }
    if (query.get('check_out_from') !== null) {
      return { body: page(lists.departures ?? []) }
    }
    return { body: page(lists.inHouse ?? []) }
  })
}

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['Date'] })
  vi.setSystemTime(NOW)
  fetchStub = installFetchStub()
  seedStoredToken()
  fetchStub.on('GET', '/auth/me', { body: TEST_USER })
  fetchStub.on('GET', '/hotels?page=', { body: hotelPage([TEST_HOTEL], 1) })
  stubLists({ arrivals: [ARRIVING, PENDING], departures: [LEAVING], inHouse: [LEAVING, STAYING] })
})

afterEach(() => {
  fetchStub.restore()
  clearStoredToken()
  vi.useRealTimers()
})

function renderDesk() {
  return renderWithAuth([{ path: ROUTES.frontDesk, element: <FrontDeskPage /> }], {
    initialEntries: [ROUTES.frontDesk],
  })
}

function listCalls() {
  return fetchStub.calls
    .filter((call) => call.method === 'GET' && call.url.includes('/bookings?'))
    .map((call) => new URL(call.url, 'http://localhost'))
}

function list(name: string) {
  return screen.getByRole('region', { name })
}

describe('the front desk', () => {
  it('asks the server for each list, dated by the hotel’s own today', async () => {
    renderDesk()
    await screen.findByRole('region', { name: 'Arrivals' })
    await waitFor(() => expect(listCalls()).toHaveLength(3))

    const [arrivals, departures, inHouse] = listCalls()
    expect(arrivals!.pathname).toBe(`/api/v1/hotels/${TEST_HOTEL.public_id}/bookings`)
    expect(arrivals!.searchParams.get('check_in_from')).toBe(TODAY)
    expect(arrivals!.searchParams.get('check_in_to')).toBe(TODAY)
    expect(arrivals!.searchParams.getAll('status').sort()).toEqual([
      'checked_in',
      'confirmed',
      'pending',
    ])
    expect(departures!.searchParams.get('check_out_from')).toBe(TODAY)
    expect(departures!.searchParams.get('check_out_to')).toBe(TODAY)
    expect(departures!.searchParams.getAll('status').sort()).toEqual(['checked_in', 'checked_out'])
    expect(inHouse!.searchParams.getAll('status')).toEqual(['checked_in'])
    expect(inHouse!.searchParams.get('check_in_from')).toBeNull()
    // One page of the largest size the router allows, oldest arrival first.
    for (const call of listCalls()) {
      expect(call.searchParams.get('page_size')).toBe('100')
      expect(call.searchParams.get('sort')).toBe('check_in_asc')
    }
  })

  it('builds the three queries from one day and nothing else', () => {
    expect(frontDeskQueries('2031-03-03')).toEqual({
      arrivals: {
        checkInFrom: '2031-03-03',
        checkInTo: '2031-03-03',
        statuses: ['pending', 'confirmed', 'checked_in'],
        sort: 'check_in_asc',
      },
      departures: {
        checkOutFrom: '2031-03-03',
        checkOutTo: '2031-03-03',
        statuses: ['checked_in', 'checked_out'],
        sort: 'check_in_asc',
      },
      inHouse: { statuses: ['checked_in'], sort: 'check_in_asc' },
    })
  })

  it('shows each list with its count, the guest, the room and the stay', async () => {
    renderDesk()
    const arrivals = await screen.findByRole('region', { name: 'Arrivals' })

    expect(within(arrivals).getByText('2')).toBeInTheDocument()
    expect(within(arrivals).getByRole('link', { name: 'Elena Papadakis' })).toHaveAttribute(
      'href',
      `/bookings/${ARRIVING.public_id}`,
    )
    expect(within(arrivals).getByText(/Room 104/)).toBeInTheDocument()
    expect(within(arrivals).getByText('No room assigned', { exact: false })).toBeInTheDocument()
    expect(within(arrivals).getAllByText(/2 nights/).length).toBeGreaterThan(0)
    expect(within(list('Departures')).getByText(/1 adult, 1 child/)).toBeInTheDocument()
    expect(within(list('In house')).getByText('Sofia Rossi')).toBeInTheDocument()
  })

  it('offers the next ordinary step for each stay, and only that', async () => {
    renderDesk()
    const arrivals = await screen.findByRole('region', { name: 'Arrivals' })

    expect(
      within(arrivals).getByRole('button', { name: 'Check in: Elena Papadakis, MH-00162' }),
    ).toBeInTheDocument()
    expect(
      within(arrivals).getByRole('button', { name: 'Confirm: Marcus Lindqvist, MH-00170' }),
    ).toBeInTheDocument()
    expect(
      within(list('Departures')).getByRole('button', { name: 'Check out: Aiko Tanaka, MH-00150' }),
    ).toBeInTheDocument()
    // In house: the guest due out today can be checked out; one staying on cannot be -- an
    // early departure reprices the stay and is done from the booking itself.
    const inHouse = list('In house')
    expect(
      within(inHouse).getByRole('button', { name: 'Check out: Aiko Tanaka, MH-00150' }),
    ).toBeInTheDocument()
    expect(within(inHouse).queryByRole('button', { name: /Sofia Rossi/ })).toBeNull()
  })

  it('checks a guest in with a status PATCH and reads the lists again', async () => {
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    fetchStub.on('PATCH', `/bookings/${ARRIVING.public_id}`, {
      body: booking({ status: 'checked_in' }),
    })
    renderDesk()
    const arrivals = await screen.findByRole('region', { name: 'Arrivals' })
    await waitFor(() => expect(listCalls()).toHaveLength(3))

    await user.click(within(arrivals).getByRole('button', { name: /Check in: Elena/ }))

    expect(await screen.findByRole('status')).toHaveTextContent('MH-00162 checked in.')
    const patch = fetchStub.calls.find((call) => call.method === 'PATCH')!
    expect(patch.url).toContain(`/hotels/${TEST_HOTEL.public_id}/bookings/${ARRIVING.public_id}`)
    expect(JSON.parse(patch.body!)).toEqual({ status: 'checked_in' })
    expect(patch.csrf).not.toBeNull()
    await waitFor(() => expect(listCalls()).toHaveLength(6))
  })

  it('explains a refusal and changes nothing on screen', async () => {
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    fetchStub.on('PATCH', `/bookings/${LEAVING.public_id}`, {
      status: 403,
      body: { error: { code: 'FORBIDDEN', message: 'Forbidden.', details: [] } },
    })
    renderDesk()
    await screen.findByRole('region', { name: 'Departures' })

    await user.click(within(list('Departures')).getByRole('button', { name: /Check out: Aiko/ }))

    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent('Nothing was changed')
    expect(alert).toHaveTextContent(/staff role/)
  })

  it('explains a conflict as a stale list, not as an error of the guest', async () => {
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    fetchStub.on('PATCH', `/bookings/${ARRIVING.public_id}`, {
      status: 409,
      body: { error: { code: 'CONFLICT', message: 'Invalid transition.', details: [] } },
    })
    renderDesk()
    const arrivals = await screen.findByRole('region', { name: 'Arrivals' })

    await user.click(within(arrivals).getByRole('button', { name: /Check in: Elena/ }))

    expect(await screen.findByRole('alert')).toHaveTextContent(/changed since this list was loaded/)
  })

  it('says a quiet day is quiet, list by list', async () => {
    stubLists({})
    renderDesk()

    expect(await screen.findByText('No one is due to arrive today.')).toBeInTheDocument()
    expect(screen.getByText('No one is due to leave today.')).toBeInTheDocument()
    expect(screen.getByText('No guest is checked in right now.')).toBeInTheDocument()
  })

  it('says when a list passes one page instead of hiding the rest', async () => {
    fetchStub.on('GET', '/bookings?', { body: page([STAYING], 140) })
    renderDesk()

    const notes = await screen.findAllByText(/Showing the first 1 of 140/)
    expect(notes).toHaveLength(3)
  })

  it('reports a failed load with a retry, never as an empty day', async () => {
    fetchStub.on('GET', '/bookings?', {
      status: 500,
      body: { error: { code: 'INTERNAL_ERROR', message: 'Boom.', details: [] } },
    })
    renderDesk()

    expect(
      await screen.findByText('The front desk is temporarily unavailable'),
    ).toBeInTheDocument()
    expect(screen.queryByText('No one is due to arrive today.')).toBeNull()
    expect(screen.getByRole('button', { name: /Try again|Retry/ })).toBeInTheDocument()
  })

  it('links to a new booking from the heading', async () => {
    renderDesk()

    expect(await screen.findByRole('link', { name: 'New booking' })).toHaveAttribute(
      'href',
      ROUTES.newBooking,
    )
  })

  it('has no accessibility violations', async () => {
    renderDesk()
    await screen.findByRole('region', { name: 'Arrivals' })

    await expectNoAxeViolations()
  })
})
