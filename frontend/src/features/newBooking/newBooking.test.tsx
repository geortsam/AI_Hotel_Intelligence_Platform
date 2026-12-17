import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'

import { bookingRequest, nightsOf } from '@/features/newBooking/stay'
import { sumMoneyStrings } from '@/lib/decimal'
import { NewBookingPage } from '@/pages/NewBookingPage'
import { BOOKING_DETAIL_PATTERN, newBookingPath, ROUTES } from '@/router/routes'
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
import type { AvailabilityResult } from '@/types/availability'
import type { Guest } from '@/types/guest'

/**
 * New booking (Stage MR): the stay, a priced choice of free rooms, the guest, the details -- and
 * the one request that books it.
 *
 * What is pinned is the shape of what the browser sends: the availability question, the guest
 * search, the guest created when one is new, and a booking request that names every night of
 * every room and **carries no price** -- the server prices the nights from the rate calendar.
 */

const BOOKING_ID = 'e5b72bf8-11a1-456b-9755-5a5ac5219782'
const GUEST_ID = '98c235eb-5ae6-4c75-a743-836e1a2b38da'

function availability(overrides: Partial<AvailabilityResult> = {}): AvailabilityResult {
  return {
    hotel_public_id: TEST_HOTEL.public_id,
    check_in: '2027-05-03',
    check_out: '2027-05-05',
    nights: 2,
    rooms_required: 1,
    sufficient: true,
    available_rooms: 3,
    room_types: [
      {
        code: 'DLX',
        name: 'Deluxe Sea View',
        max_occupancy: 4,
        standard_occupancy: 3,
        base_price: '195.00',
        currency: 'EUR',
        available_count: 2,
        requested_count: null,
        stay_total: '390.10',
        average_nightly_rate: '195.05',
        rooms: [
          { room_number: '201', floor: 2 },
          { room_number: '202', floor: 2 },
        ],
      },
      {
        code: 'STD',
        name: 'Standard Double',
        max_occupancy: 2,
        standard_occupancy: 2,
        base_price: '120.00',
        currency: 'EUR',
        available_count: 1,
        requested_count: null,
        stay_total: '240.20',
        average_nightly_rate: '120.10',
        rooms: [{ room_number: '104', floor: null }],
      },
    ],
    ...overrides,
  }
}

function guest(overrides: Partial<Guest> = {}): Guest {
  return {
    hotel_public_id: TEST_HOTEL.public_id,
    public_id: GUEST_ID,
    first_name: 'Elena',
    last_name: 'Papadakis',
    email: 'elena.papadakis@example.test',
    phone: '+30 210 555 0142',
    country_code: 'GR',
    preferred_language: 'el',
    date_of_birth: null,
    marketing_opt_in: false,
    notes: null,
    created_at: '2026-02-11T09:15:00+02:00',
    updated_at: '2026-09-01T14:40:00+03:00',
    ...overrides,
  }
}

let fetchStub: FetchStub

beforeEach(() => {
  fetchStub = installFetchStub()
  seedStoredToken()
  fetchStub.on('GET', '/auth/me', { body: TEST_USER })
  fetchStub.on('GET', '/hotels?page=', { body: hotelPage([TEST_HOTEL], 1) })
  fetchStub.on('GET', '/availability', { body: availability() })
  fetchStub.on('GET', '/guests?page=', {
    body: { items: [guest()], total: 1, page: 1, page_size: 8, pages: 1 },
  })
  fetchStub.on('POST', '/bookings', { status: 201, body: { public_id: BOOKING_ID } })
})

afterEach(() => {
  fetchStub.restore()
  clearStoredToken()
})

function renderPage(entry: string = ROUTES.newBooking) {
  return renderWithAuth(
    [
      { path: ROUTES.newBooking, element: <NewBookingPage /> },
      { path: BOOKING_DETAIL_PATTERN, element: <p>The booking page</p> },
    ],
    { initialEntries: [entry] },
  )
}

function lastCall(method: string, fragment: string) {
  return [...fetchStub.calls]
    .reverse()
    .find((call) => call.method === method && call.url.includes(fragment))
}

async function searchStay(user: ReturnType<typeof userEvent.setup>) {
  await user.clear(await screen.findByLabelText('Check-in'))
  await user.type(screen.getByLabelText('Check-in'), '2027-05-03')
  await user.clear(screen.getByLabelText('Check-out'))
  await user.type(screen.getByLabelText('Check-out'), '2027-05-05')
  await user.click(screen.getByRole('button', { name: 'Find rooms' }))
  // Generous: under a full parallel run the role query itself is slow, not the page.
  await screen.findByRole('heading', { name: 'Deluxe Sea View' }, { timeout: 5000 })
}

async function chooseElena(user: ReturnType<typeof userEvent.setup>) {
  await user.type(screen.getByRole('searchbox', { name: 'Find a guest' }), 'elena')
  await user.click(await screen.findByRole('button', { name: /Elena Papadakis/ }))
}

describe('the stay', () => {
  it('lists every night of a stay, and none for a range that is not one', () => {
    expect(nightsOf('2027-05-03', '2027-05-06')).toEqual(['2027-05-03', '2027-05-04', '2027-05-05'])
    expect(nightsOf('2027-12-31', '2028-01-01')).toEqual(['2027-12-31'])
    expect(nightsOf('2027-05-03', '2027-05-03')).toEqual([])
    expect(nightsOf('2027-05-05', '2027-05-03')).toEqual([])
  })

  it('adds money as money: two quotes of .10 and .20 make .30', () => {
    expect(sumMoneyStrings(['0.10', '0.20'])).toBe('0.30')
    expect(sumMoneyStrings(['390.10', '240.20'])).toBe('630.30')
    expect(sumMoneyStrings(['1.5', '2'])).toBe('3.50')
    expect(sumMoneyStrings([])).toBe('0.00')
    expect(sumMoneyStrings(['-5.25', '10'])).toBe('4.75')
    expect(() => sumMoneyStrings(['1.555'])).toThrow(RangeError)
    expect(() => sumMoneyStrings(['abc'])).toThrow(RangeError)
  })

  it('builds a request that prices nothing and names every night of every room', () => {
    const request = bookingRequest(
      GUEST_ID,
      '2027-05-03',
      '2027-05-05',
      [
        { roomNumber: '201', roomTypeCode: 'DLX', adults: 2, children: 1 },
        { roomNumber: '104', roomTypeCode: 'STD', adults: 1, children: 0 },
      ],
      { status: 'confirmed', source: 'phone', channelReference: '  ', specialRequests: ' Late arrival ' },
    )
    expect(request).toEqual({
      guest_public_id: GUEST_ID,
      check_in_date: '2027-05-03',
      check_out_date: '2027-05-05',
      status: 'confirmed',
      source: 'phone',
      adults: 3,
      children: 1,
      special_requests: 'Late arrival',
      rooms: [
        {
          room_number: '201',
          adults: 2,
          children: 1,
          nights: [{ stay_date: '2027-05-03' }, { stay_date: '2027-05-04' }],
        },
        {
          room_number: '104',
          adults: 1,
          children: 0,
          nights: [{ stay_date: '2027-05-03' }, { stay_date: '2027-05-04' }],
        },
      ],
    })
    expect(JSON.stringify(request)).not.toMatch(/total_amount|rate/)
  })
})

describe('the new booking page', () => {
  it('asks availability for the stay and shows each free room type with its price', async () => {
    const user = userEvent.setup()
    renderPage()
    await searchStay(user)

    const url = new URL(lastCall('GET', '/availability')!.url, 'http://localhost')
    expect(url.pathname).toBe(`/api/v1/hotels/${TEST_HOTEL.public_id}/availability`)
    expect(url.searchParams.get('check_in')).toBe('2027-05-03')
    expect(url.searchParams.get('check_out')).toBe('2027-05-05')
    expect(screen.getByText(/EUR\s390\.10 for the stay/)).toBeInTheDocument()
    expect(screen.getByText(/EUR\s195\.05 a night/)).toBeInTheDocument()
    expect(screen.getByRole('checkbox', { name: /Room 201/ })).not.toBeChecked()
  })

  it('refuses a stay that ends before it starts, without asking the server', async () => {
    const user = userEvent.setup()
    renderPage()
    await user.clear(await screen.findByLabelText('Check-in'))
    await user.type(screen.getByLabelText('Check-in'), '2027-05-05')
    await user.clear(screen.getByLabelText('Check-out'))
    await user.type(screen.getByLabelText('Check-out'), '2027-05-03')
    const before = fetchStub.calls.filter((call) => call.url.includes('/availability')).length

    await user.click(screen.getByRole('button', { name: 'Find rooms' }))

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'The check-out day must be after the check-in day.',
    )
    expect(fetchStub.calls.filter((call) => call.url.includes('/availability'))).toHaveLength(before)
  })

  it('opens from an availability answer with the stay searched and a room picked', async () => {
    renderPage(newBookingPath({ checkIn: '2027-05-03', checkOut: '2027-05-05', roomTypeCode: 'STD', adults: 2 }))

    expect(await screen.findByRole('checkbox', { name: /Room 104/ })).toBeChecked()
    const summary = screen.getByRole('region', { name: 'Summary' })
    expect(within(summary).getByText('104')).toBeInTheDocument()
    expect(within(summary).getByText(/^EUR\s240\.20$/)).toBeInTheDocument()
  })

  it('totals the quotes of every picked room exactly', async () => {
    const user = userEvent.setup()
    renderPage()
    await searchStay(user)

    await user.click(screen.getByRole('checkbox', { name: /Room 201/ }))
    await user.click(screen.getByRole('checkbox', { name: /Room 104/ }))

    const summary = screen.getByRole('region', { name: 'Summary' })
    expect(within(summary).getByText('201, 104')).toBeInTheDocument()
    expect(within(summary).getByText(/^EUR\s630\.30$/)).toBeInTheDocument()
  })

  it('keeps the button disabled, and says why, until rooms and a guest are chosen', async () => {
    const user = userEvent.setup()
    renderPage()
    const create = await screen.findByRole('button', { name: 'Create booking' })
    expect(create).toBeDisabled()
    expect(create).toHaveAccessibleDescription('Find rooms for the stay first.')

    await searchStay(user)
    expect(create).toHaveAccessibleDescription('Pick at least one room.')
    await user.click(screen.getByRole('checkbox', { name: /Room 201/ }))
    expect(create).toHaveAccessibleDescription(/Choose the guest/)

    await chooseElena(user)
    expect(create).toBeEnabled()
  })

  it('shows each matching guest masked, as every booking screen does, with the day they were added', async () => {
    const user = userEvent.setup()
    renderPage()
    await user.type(await screen.findByRole('searchbox', { name: 'Find a guest' }), 'elena')
    const match = await screen.findByRole('button', { name: /Elena Papadakis/ })

    expect(match).toHaveTextContent('e••••••@example.test · ••• 0142 · on file since 11 Feb 2026')
    expect(match).not.toHaveTextContent('elena.papadakis')
    expect(match).not.toHaveTextContent('555')
  })

  it('books an existing guest with one request and opens the booking', async () => {
    const user = userEvent.setup()
    renderPage()
    await searchStay(user)
    await user.click(screen.getByRole('checkbox', { name: /Room 201/ }))
    await chooseElena(user)
    await user.selectOptions(screen.getByLabelText('Source'), 'phone')
    await user.type(screen.getByLabelText('Special requests (optional)'), 'High floor')

    await user.click(screen.getByRole('button', { name: 'Create booking' }))

    expect(await screen.findByText('The booking page')).toBeInTheDocument()
    const search = new URL(lastCall('GET', '/guests?page=')!.url, 'http://localhost')
    expect(search.searchParams.get('q')).toBe('elena')
    expect(fetchStub.calls.some((call) => call.method === 'POST' && call.url.endsWith('/guests'))).toBe(
      false,
    )
    const post = lastCall('POST', '/bookings')!
    expect(post.url).toContain(`/hotels/${TEST_HOTEL.public_id}/bookings`)
    expect(JSON.parse(post.body!)).toEqual({
      guest_public_id: GUEST_ID,
      check_in_date: '2027-05-03',
      check_out_date: '2027-05-05',
      status: 'confirmed',
      source: 'phone',
      adults: 2,
      children: 0,
      special_requests: 'High floor',
      rooms: [
        {
          room_number: '201',
          adults: 2,
          children: 0,
          nights: [{ stay_date: '2027-05-03' }, { stay_date: '2027-05-04' }],
        },
      ],
    })
  })

  it('creates a new guest first, and never twice when the booking is retried', async () => {
    const user = userEvent.setup()
    fetchStub.on('POST', '/guests', {
      status: 201,
      body: guest({ public_id: 'a1b2c3d4-e5f6-4a7b-8c9d-0e1f2a3b4c5d', first_name: 'Nora', last_name: 'Berg', email: null, phone: null }),
    })
    fetchStub.on('POST', '/bookings', {
      status: 503,
      body: { error: { code: 'SERVICE_UNAVAILABLE', message: 'Try later.', details: [] } },
    })
    renderPage()
    await searchStay(user)
    await user.click(screen.getByRole('checkbox', { name: /Room 104/ }))
    await user.type(screen.getByRole('searchbox', { name: 'Find a guest' }), 'Nora Berg')
    await user.click(screen.getByRole('button', { name: 'New guest' }))
    expect(screen.getByLabelText('First name')).toHaveValue('Nora')
    expect(screen.getByLabelText('Last name')).toHaveValue('Berg')

    await user.click(screen.getByRole('button', { name: 'Create booking' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Nothing was booked')

    const guestPosts = () =>
      fetchStub.calls.filter((call) => call.method === 'POST' && call.url.endsWith('/guests'))
    expect(guestPosts()).toHaveLength(1)
    expect(JSON.parse(guestPosts()[0]!.body!)).toEqual({ first_name: 'Nora', last_name: 'Berg' })

    fetchStub.on('POST', '/bookings', { status: 201, body: { public_id: BOOKING_ID } })
    await user.click(screen.getByRole('button', { name: 'Create booking' }))
    expect(await screen.findByText('The booking page')).toBeInTheDocument()
    expect(guestPosts()).toHaveLength(1)
    expect(JSON.parse(lastCall('POST', '/bookings')!.body!).guest_public_id).toBe(
      'a1b2c3d4-e5f6-4a7b-8c9d-0e1f2a3b4c5d',
    )
  })

  it('explains a room taken since the search as a reason to search again', async () => {
    const user = userEvent.setup()
    fetchStub.on('POST', '/bookings', {
      status: 409,
      body: { error: { code: 'CONFLICT', message: 'Room unavailable.', details: [] } },
    })
    renderPage()
    await searchStay(user)
    await user.click(screen.getByRole('checkbox', { name: /Room 201/ }))
    await chooseElena(user)

    await user.click(screen.getByRole('button', { name: 'Create booking' }))

    expect(await screen.findByRole('alert')).toHaveTextContent(/Search again to see what is free now/)
    expect(screen.queryByText('The booking page')).toBeNull()
  })

  it('says when nothing is free', async () => {
    const user = userEvent.setup()
    fetchStub.on('GET', '/availability', {
      body: availability({ room_types: [], available_rooms: 0, sufficient: false }),
    })
    renderPage()
    await user.click(await screen.findByRole('button', { name: 'Find rooms' }))

    expect(await screen.findByText(/Nothing is free for/)).toBeInTheDocument()
  })

  it('has no accessibility violations with rooms and a new guest on screen', async () => {
    const user = userEvent.setup()
    renderPage()
    await searchStay(user)
    await user.click(screen.getByRole('checkbox', { name: /Room 201/ }))
    await user.click(screen.getByRole('button', { name: 'New guest' }))

    await expectNoAxeViolations()
  })
})

describe('the route', () => {
  it('builds the prefilled link the availability page uses', () => {
    expect(newBookingPath({ checkIn: '2027-05-03', checkOut: '2027-05-05', roomTypeCode: 'DLX', adults: 2 })).toBe(
      '/bookings/new?check_in=2027-05-03&check_out=2027-05-05&room_type=DLX&adults=2',
    )
    expect(newBookingPath()).toBe('/bookings/new')
  })
})

