import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { weekdayOf } from '@/features/rates/RateGrid'
import { RatesPage } from '@/pages/RatesPage'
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
import type { RateCalendar, RateSuggestions } from '@/types/rate'

/**
 * Rates (Stage MR): the rate calendar, the change form and the demand suggestions.
 *
 * What is pinned: the window the page asks for (two weeks from the hotel's today), how a set
 * night is told from a base-price one, the exact body of every change -- a weekday choice is
 * sent only when it narrows anything, and clearing sends `rate: null` -- and that a refusal
 * says who may change rates.
 */

// 22:30 UTC on 1 March is 2 March in Athens (UTC+2 in winter): the page's today.
const NOW = new Date('2027-03-01T22:30:00Z')
const TODAY = '2027-03-02'
const LAST = '2027-03-15'

function datesFrom(start: string, count: number): string[] {
  const [y, m, d] = start.split('-').map(Number) as [number, number, number]
  return Array.from({ length: count }, (_, i) =>
    new Date(Date.UTC(y, m - 1, d + i)).toISOString().slice(0, 10),
  )
}

function calendar(from = TODAY): RateCalendar {
  const dates = datesFrom(from, 14)
  return {
    hotel_public_id: TEST_HOTEL.public_id,
    date_from: dates[0]!,
    date_to: dates[13]!,
    room_types: [
      {
        room_type_code: 'DBL',
        room_type_name: 'Double Room',
        currency: 'EUR',
        base_price: '100.00',
        days: dates.map((stay_date, i) => ({
          stay_date,
          rate: i === 3 ? '140.00' : '100.00',
          is_override: i === 3,
        })),
      },
      {
        room_type_code: 'STE',
        room_type_name: 'Suite',
        currency: 'EUR',
        base_price: '250.00',
        days: dates.map((stay_date) => ({ stay_date, rate: '250.00', is_override: false })),
      },
    ],
  }
}

function suggestions(items: RateSuggestions['suggestions'] = []): RateSuggestions {
  return { hotel_public_id: TEST_HOTEL.public_id, date_from: TODAY, date_to: LAST, suggestions: items }
}

const RAISE = {
  room_type_code: 'DBL',
  stay_date: '2027-03-05',
  currency: 'EUR',
  current_rate: '100.00',
  suggested_rate: '120.00',
  direction: 'raise' as const,
  rooms_sold: 4,
  rooms_total: 4,
  occupancy: '1.0000',
  reason: 'Nearly sold out: 90% or more of these rooms are already booked.',
}

let fetchStub: FetchStub

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['Date'] })
  vi.setSystemTime(NOW)
  fetchStub = installFetchStub()
  seedStoredToken()
  fetchStub.on('GET', '/auth/me', { body: TEST_USER })
  fetchStub.on('GET', '/hotels?page=', { body: hotelPage([TEST_HOTEL], 1) })
  fetchStub.on('GET', '/rates/suggestions', { body: suggestions([RAISE]) })
  fetchStub.on('GET', '/rates?', ({ url }) => {
    const from = new URL(url, 'http://localhost').searchParams.get('date_from') ?? TODAY
    return { body: calendar(from) }
  })
  fetchStub.on('POST', '/rates/updates', { body: calendar() })
})

afterEach(() => {
  fetchStub.restore()
  clearStoredToken()
  vi.useRealTimers()
})

function renderRates() {
  return renderWithAuth([{ path: ROUTES.rates, element: <RatesPage /> }], {
    initialEntries: [ROUTES.rates],
  })
}

function calls(method: string, fragment: string) {
  return fetchStub.calls
    .filter((call) => call.method === method && call.url.includes(fragment))
    .map((call) => ({ ...call, parsed: new URL(call.url, 'http://localhost') }))
}

function lastPostBody() {
  const posts = calls('POST', '/rates/updates')
  return JSON.parse(posts[posts.length - 1]!.body!) as Record<string, unknown>
}

describe('the rate calendar', () => {
  it('asks for two weeks from the hotel’s own today, calendar and suggestions alike', async () => {
    renderRates()
    await screen.findByRole('table')

    const [read] = calls('GET', '/rates?')
    expect(read!.parsed.pathname).toBe(`/api/v1/hotels/${TEST_HOTEL.public_id}/rates`)
    expect(read!.parsed.searchParams.get('date_from')).toBe(TODAY)
    expect(read!.parsed.searchParams.get('date_to')).toBe(LAST)
    const [advice] = calls('GET', '/rates/suggestions')
    expect(advice!.parsed.searchParams.get('date_from')).toBe(TODAY)
    expect(advice!.parsed.searchParams.get('date_to')).toBe(LAST)
  })

  it('shows a row per room type and a column per night, naming the set nights', async () => {
    renderRates()
    const table = await screen.findByRole('table')

    expect(within(table).getAllByRole('columnheader')).toHaveLength(15)
    expect(within(table).getByRole('rowheader', { name: /Double Room/ })).toBeInTheDocument()
    expect(within(table).getByRole('rowheader', { name: /Suite/ })).toBeInTheDocument()
    // Exactly one night is set on the calendar, and it says so in words.
    const set = within(table).getAllByText('(set)')
    expect(set).toHaveLength(1)
    expect(set[0]!.closest('td')).toHaveTextContent(/EUR\s140\.00/)
    expect(table.querySelector('caption')).toHaveTextContent(/set on the calendar/)
  })

  it('names weekdays in UTC, so no time zone moves a day', () => {
    expect(weekdayOf('2027-03-05')).toBe('Fri')
    expect(weekdayOf('2027-03-07')).toBe('Sun')
  })

  it('moves a fortnight at a time, never into the past', async () => {
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    renderRates()
    await screen.findByRole('table')

    expect(screen.getByRole('button', { name: 'Previous two weeks' })).toBeDisabled()
    await user.click(screen.getByRole('button', { name: 'Next two weeks' }))
    await waitFor(() => {
      const reads = calls('GET', '/rates?')
      expect(reads[reads.length - 1]!.parsed.searchParams.get('date_from')).toBe('2027-03-16')
    })
    await user.click(screen.getByRole('button', { name: 'Today' }))
    await waitFor(() => {
      const reads = calls('GET', '/rates?')
      expect(reads[reads.length - 1]!.parsed.searchParams.get('date_from')).toBe(TODAY)
    })
  })
})

describe('changing rates', () => {
  it('sets a rate for a range on every night, without a weekday list', async () => {
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    renderRates()
    await screen.findByRole('table')

    await user.type(screen.getByLabelText('Nightly rate (EUR)'), '135.5')
    await user.click(screen.getByRole('button', { name: 'Apply rate' }))

    await waitFor(() => expect(calls('POST', '/rates/updates')).toHaveLength(1))
    expect(lastPostBody()).toEqual({
      room_type_code: 'DBL',
      date_from: TODAY,
      date_to: '2027-03-08',
      // As typed: the server stores it at the column's scale; the client never rewrites it.
      rate: '135.5',
    })
    expect(await screen.findByRole('status')).toHaveTextContent(
      /Saved\. Double Room: .* set to EUR\s135\.50\./,
    )
    // Read again, so the grid shows what the server now holds.
    await waitFor(() => expect(calls('GET', '/rates?').length).toBeGreaterThan(1))
  })

  it('sends only the weekdays chosen, Monday as 0', async () => {
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    renderRates()
    await screen.findByRole('table')

    for (const day of ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Sunday']) {
      await user.click(screen.getByRole('checkbox', { name: day }))
    }
    await user.selectOptions(screen.getByLabelText('Room type'), 'STE')
    await user.type(screen.getByLabelText('Nightly rate (EUR)'), '300')
    await user.click(screen.getByRole('button', { name: 'Apply rate' }))

    await waitFor(() => expect(calls('POST', '/rates/updates')).toHaveLength(1))
    expect(lastPostBody()).toEqual({
      room_type_code: 'STE',
      date_from: TODAY,
      date_to: '2027-03-08',
      rate: '300',
      weekdays: [4, 5],
    })
  })

  it('returns nights to the base price with an explicit null', async () => {
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    renderRates()
    await screen.findByRole('table')

    await user.click(screen.getByRole('radio', { name: /Return to the base price/ }))
    await user.click(screen.getByRole('button', { name: 'Clear rates' }))

    await waitFor(() => expect(calls('POST', '/rates/updates')).toHaveLength(1))
    expect(lastPostBody()).toMatchObject({ room_type_code: 'DBL', rate: null })
  })

  it('refuses what the server would refuse, at the field', async () => {
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    renderRates()
    await screen.findByRole('table')

    await user.type(screen.getByLabelText('Nightly rate (EUR)'), '12.345')
    await user.click(screen.getByRole('button', { name: 'Apply rate' }))
    expect(await screen.findByRole('alert')).toHaveTextContent(/amount, such as 120 or 99\.50/)

    await user.clear(screen.getByLabelText('Nightly rate (EUR)'))
    await user.type(screen.getByLabelText('Nightly rate (EUR)'), '120')
    for (const day of ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']) {
      await user.click(screen.getByRole('checkbox', { name: day }))
    }
    await user.click(screen.getByRole('button', { name: 'Apply rate' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Choose at least one weekday.')
    expect(calls('POST', '/rates/updates')).toHaveLength(0)
  })

  it('says only a manager or owner can change rates when the server says 403', async () => {
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    fetchStub.on('POST', '/rates/updates', {
      status: 403,
      body: { error: { code: 'FORBIDDEN', message: 'Forbidden.', details: [] } },
    })
    renderRates()
    await screen.findByRole('table')

    await user.type(screen.getByLabelText('Nightly rate (EUR)'), '90')
    await user.click(screen.getByRole('button', { name: 'Apply rate' }))

    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent('Nothing was changed')
    expect(alert).toHaveTextContent('Only a manager or owner of this property can change its rates.')
  })
})

describe('suggestions', () => {
  it('lists each with the change, the reason and what is sold', async () => {
    renderRates()
    const region = await screen.findByRole('heading', { name: 'Suggestions' })
    const section = region.closest('section')!

    expect(within(section).getByText(/Fri 5 Mar 2027/)).toBeInTheDocument()
    expect(within(section).getByText(/Nearly sold out/)).toBeInTheDocument()
    expect(within(section).getByText(/4 of 4 sold \(100(\.0)?%\)/)).toBeInTheDocument()
    expect(within(section).getByText('suggested rise')).toBeInTheDocument()
  })

  it('applies one night with one request, and nothing else', async () => {
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    renderRates()
    await screen.findByRole('table')

    await user.click(
      screen.getByRole('button', { name: /Apply EUR\s120\.00 to Double Room on 5 Mar 2027/ }),
    )

    await waitFor(() => expect(calls('POST', '/rates/updates')).toHaveLength(1))
    expect(lastPostBody()).toEqual({
      room_type_code: 'DBL',
      date_from: '2027-03-05',
      date_to: '2027-03-05',
      rate: '120.00',
    })
  })

  it('says which room type and night an applied suggestion changed', async () => {
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    renderRates()
    await screen.findByRole('table')

    await user.click(
      screen.getByRole('button', { name: /Apply EUR\s120\.00 to Double Room on 5 Mar 2027/ }),
    )

    expect(await screen.findByRole('status')).toHaveTextContent(
      /^Saved\. Double Room: 5 Mar 2027 set to EUR\s120\.00\.$/,
    )
  })

  it('says when there is nothing to suggest', async () => {
    fetchStub.on('GET', '/rates/suggestions', { body: suggestions([]) })
    renderRates()

    expect(await screen.findByText(/No suggestions for these nights/)).toBeInTheDocument()
  })
})

describe('the page', () => {
  it('reports a failed load with a retry, never as an empty calendar', async () => {
    fetchStub.on('GET', '/rates?', {
      status: 500,
      body: { error: { code: 'INTERNAL_ERROR', message: 'Boom.', details: [] } },
    })
    renderRates()

    expect(await screen.findByText('Rates are temporarily unavailable')).toBeInTheDocument()
    expect(screen.queryByRole('table')).toBeNull()
  })

  it('has no accessibility violations', async () => {
    renderRates()
    await screen.findByRole('table')

    await expectNoAxeViolations()
  })
})
