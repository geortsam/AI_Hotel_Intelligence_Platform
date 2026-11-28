import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { IntelligencePage } from '@/pages/IntelligencePage'
import { ROUTES } from '@/router/routes'
import {
  clearStoredToken,
  hotelPage,
  installFetchStub,
  renderWithAuth,
  seedStoredToken,
  TEST_HOTEL,
  TEST_TOKEN,
  TEST_USER,
  type FetchStub,
  stubCompactViewport,
} from '@/test/harness'
import { expectNoAxeViolations } from '@/test/axe'
import type {
  AnomalyReport,
  DemandTrend,
  InsightsReport,
  OccupancyForecast,
  PrioritiesReport,
  RevenueForecast,
} from '@/types/intelligence'

/**
 * Forecasts, demand trend, anomalies and findings.
 *
 * Mocked at `fetch`, so the exact path, method and query surface are observable. Five things
 * this file is mostly about:
 *
 * * **facts and predictions stay apart** — the on-the-books figure and the prediction are
 *   rendered as two separate values and are never summed or averaged;
 * * **nothing is invented** — a null prediction reads "No prediction", never zero, and an
 *   empty result is an honest empty state rather than a reassuring sentence;
 * * **every request is hotel-scoped** by the public identifier from the shared picker;
 * * **only the documented parameters are sent** — the backend ignores unknown ones silently,
 *   so an invented control would look like it worked;
 * * **no figure is derived in the browser** — thresholds, verdicts and severities are all
 *   the server's.
 */

/* --- fixtures --------------------------------------------------------------------------- */

const MODEL = {
  model_name: 'seasonal-naive-dow-median',
  model_version: '1.0.0',
  methodology: 'Day-of-week seasonal median over the training window.',
  generated_at: '2026-09-12T00:36:25.601169Z',
}

function occupancyForecast(overrides: Partial<OccupancyForecast> = {}): OccupancyForecast {
  return {
    hotel_public_id: TEST_HOTEL.public_id,
    model: MODEL,
    training_window: {
      date_from: '2026-06-15',
      date_to: '2026-09-12',
      days: 90,
      observations: 90,
    },
    horizon: { date_from: '2026-09-13', date_to: '2026-09-15', days: 3 },
    points: [
      {
        date: '2026-09-13',
        on_the_books_room_nights: 10,
        available_room_nights: 16,
        predicted_room_nights: '2.5000',
        predicted_occupancy_rate: '0.1563',
        interval_lower: '0.0000',
        interval_upper: '9.7647',
        confidence_level: '0.95',
        method: 'seasonal_dow_median',
        observations: 12,
        capacity_clamped: false,
      },
      {
        date: '2026-09-14',
        on_the_books_room_nights: 8,
        available_room_nights: 16,
        predicted_room_nights: null,
        predicted_occupancy_rate: null,
        interval_lower: null,
        interval_upper: null,
        confidence_level: null,
        method: 'insufficient_data',
        observations: 0,
        capacity_clamped: false,
      },
      {
        date: '2026-09-15',
        on_the_books_room_nights: 5,
        available_room_nights: 16,
        predicted_room_nights: '4.0000',
        predicted_occupancy_rate: '0.2500',
        interval_lower: '1.0000',
        interval_upper: '7.0000',
        confidence_level: '0.95',
        method: 'overall_median',
        observations: 30,
        capacity_clamped: true,
      },
    ],
    ...overrides,
  }
}

function revenueForecast(overrides: Partial<RevenueForecast> = {}): RevenueForecast {
  return {
    hotel_public_id: TEST_HOTEL.public_id,
    model: MODEL,
    training_window: { date_from: '2026-06-15', date_to: '2026-09-12', days: 90, observations: 90 },
    horizon: { date_from: '2026-09-13', date_to: '2026-09-14', days: 2 },
    currencies: [
      {
        currency: 'EUR',
        points: [
          {
            date: '2026-09-13',
            on_the_books_room_revenue: '1575.00',
            predicted_room_revenue: '337.50',
            interval_lower: '0.00',
            interval_upper: '1318.24',
            confidence_level: '0.95',
            method: 'seasonal_dow_median',
            observations: 12,
          },
          {
            date: '2026-09-14',
            on_the_books_room_revenue: '900.00',
            predicted_room_revenue: null,
            interval_lower: null,
            interval_upper: null,
            confidence_level: null,
            method: 'insufficient_data',
            observations: 0,
          },
        ],
      },
    ],
    is_multi_currency: false,
    ...overrides,
  }
}

function demandTrend(overrides: Partial<DemandTrend> = {}): DemandTrend {
  return {
    hotel_public_id: TEST_HOTEL.public_id,
    model: MODEL,
    window: { date_from: '2026-06-15', date_to: '2026-09-12', days: 90, observations: 90 },
    metric: 'bookings_created',
    direction: 'increasing',
    earlier_median: '2',
    recent_median: '5',
    relative_change: '1.5000',
    threshold: '0.10',
    ...overrides,
  }
}

function anomalyReport(overrides: Partial<AnomalyReport> = {}): AnomalyReport {
  return {
    hotel_public_id: TEST_HOTEL.public_id,
    model: MODEL,
    window: { date_from: '2026-06-15', date_to: '2026-09-12', days: 90, observations: 90 },
    metrics_scanned: ['bookings_created', 'occupied_room_nights', 'room_revenue[EUR]'],
    metrics_not_assessed: [],
    anomalies: [
      {
        metric: 'occupied_room_nights',
        date: '2026-08-14',
        value: '16',
        median: '4',
        median_absolute_deviation: '1.5',
        modified_z_score: '5.3960',
        threshold: '3.5',
        direction: 'above',
      },
    ],
    ...overrides,
  }
}

function insightsReport(overrides: Partial<InsightsReport> = {}): InsightsReport {
  return {
    hotel_public_id: TEST_HOTEL.public_id,
    model: MODEL,
    window: { date_from: '2026-06-15', date_to: '2026-09-12', days: 90, observations: 90 },
    horizon: { date_from: '2026-09-13', date_to: '2026-09-19', days: 7 },
    insights: [
      {
        type: 'demand_trend',
        severity: 'info',
        title: 'Booking demand is increasing',
        explanation: 'Median bookings taken per day moved from 2 to 5.',
        supporting_metrics: [
          { name: 'earlier_median', value: '2' },
          { name: 'threshold', value: '0.10' },
          { name: 'forecast_revenue', value: '1200.00', currency: 'EUR' },
        ],
        date_from: '2026-06-15',
        date_to: '2026-09-12',
        confidence: null,
      },
      {
        type: 'anomaly',
        severity: 'warning',
        title: 'Unusual occupancy on 14 August',
        explanation: 'The modified z-score of 5.3960 exceeds the threshold of 3.5.',
        supporting_metrics: [{ name: 'modified_z_score', value: '5.3960' }],
        date_from: '2026-08-14',
        date_to: '2026-08-14',
        confidence: '0.95',
      },
    ],
    ...overrides,
  }
}

/** Transcribed from a live `GET …/intelligence/priorities` response's shape. */
function prioritiesReport(overrides: Partial<PrioritiesReport> = {}): PrioritiesReport {
  return {
    hotel_public_id: TEST_HOTEL.public_id,
    method: {
      ranking: 'seasonal-naive-dow-median',
      ranking_version: '1.0.0',
      training_days: 90,
      horizon_days: 14,
      k: 3,
      evaluation_protocol: 'insight_ranking_v1',
      evaluation_protocol_checksum: 'e'.repeat(64),
      baseline: 'same_weekday_last_week',
    },
    window: { date_from: '2026-06-15', date_to: '2026-09-12', days: 90, observations: 90 },
    horizon: { date_from: '2026-09-13', date_to: '2026-09-26', days: 14 },
    items: [
      {
        rank: 1,
        kind: 'upcoming_peak_day',
        date_from: '2026-09-18',
        date_to: '2026-09-18',
        measure: 'occupied_room_nights',
        figures: [
          {
            name: 'predicted_room_nights',
            value: '14.0',
            unit: 'room_nights',
            source: 'IntelligenceService.occupancy_forecast',
          },
        ],
        observation: '2026-09-18 ranks 1 of 14 upcoming days by forecast occupied room nights.',
        comparison: null,
        limitation: 'A forecast, not a booking.',
        look_at: {
          view: 'occupancy_forecast',
          path: `/api/v1/hotels/${TEST_HOTEL.public_id}/intelligence/forecast/occupancy`,
          date_from: '2026-09-13',
          date_to: '2026-09-26',
        },
      },
      {
        rank: 2,
        kind: 'observed_anomaly',
        date_from: '2026-08-14',
        date_to: '2026-08-14',
        measure: 'occupied_room_nights',
        figures: [
          { name: 'modified_z_score', value: '5.3960', unit: 'z_score', source: 'IntelligenceService.anomalies' },
        ],
        observation: 'On 2026-08-14 occupied_room_nights was 16, above the window median of 4.',
        comparison: 'The threshold is 3.5.',
        limitation: 'A statistical flag over the observation window.',
        look_at: {
          view: 'anomalies',
          path: `/api/v1/hotels/${TEST_HOTEL.public_id}/intelligence/anomalies`,
          date_from: '2026-06-15',
          date_to: '2026-09-12',
        },
      },
    ],
    ...overrides,
  }
}

function errorBody(code: string, message: string) {
  return { error: { code, message, details: [] } }
}

/* --- the Stage 7.4 section's four reads ---------------------------------------------------
 *
 * Minimal but well-formed: enough for the trained-model section to render without error, so
 * that this file's assertions are about the statistical forecaster and not about a neighbour
 * that failed to load. The section's own behaviour is tested in `features/forecastPerformance/`.
 */

const MODEL_MEASUREMENT = {
  protocol_version: 'accuracy_v1',
  protocol_checksum: 'f'.repeat(64),
  establishes_production_accuracy: false,
  statement: 'These figures establish no production accuracy.',
}

function modelPerformanceDaily() {
  return {
    hotel_public_id: TEST_HOTEL.public_id,
    range: { date_from: '2026-06-15', date_to: '2026-09-12', days: 90 },
    days: [],
  }
}

function modelPerformancePredictions() {
  return { items: [], total: 0, page: 1, page_size: 100, pages: 0 }
}

function modelPerformanceAccuracy() {
  return {
    hotel_public_id: TEST_HOTEL.public_id,
    as_of_date: '2026-09-12',
    window_from: '2026-06-15',
    window_to: '2026-09-12',
    scored_from: null,
    scored_to: null,
    settlement_lag_days: 28,
    candidates: 0,
    ineligible_by_settlement: 0,
    out_of_scope_model_digest: 0,
    unsettled_allocations: 0,
    settled: true,
    by_model_version: [],
    measurement: MODEL_MEASUREMENT,
  }
}

function modelPerformanceDistribution() {
  return {
    hotel_public_id: TEST_HOTEL.public_id,
    observed: {
      window_from: '2026-06-15',
      window_to: '2026-09-12',
      candidates: 0,
      out_of_scope_model_digest: 0,
      by_model_version: [],
    },
    comparison: null,
    measurement: { ...MODEL_MEASUREMENT, protocol_version: 'distribution_v1' },
  }
}

/* --- harness ---------------------------------------------------------------------------- */

let fetchStub: FetchStub

beforeEach(() => {
  /*
   * The page computes its dates from "today in the hotel's zone", so the clock is pinned --
   * otherwise every request assertion would drift with the calendar.
   *
   * Only `Date` is faked. Faking the timers as well freezes the clock that
   * `waitFor`/`findBy*` poll on, and every async assertion then times out waiting for a
   * tick that never comes.
   */
  vi.useFakeTimers({ toFake: ['Date'] })
  vi.setSystemTime(new Date('2026-09-12T09:00:00Z'))

  fetchStub = installFetchStub()
  seedStoredToken()
  fetchStub.on('GET', '/auth/me', { body: TEST_USER })
  fetchStub.on('GET', '/hotels?page=', { body: hotelPage([TEST_HOTEL], 1) })
  fetchStub.on('GET', '/forecast/occupancy', { body: occupancyForecast() })
  fetchStub.on('GET', '/forecast/revenue', { body: revenueForecast() })
  fetchStub.on('GET', '/demand-trend', { body: demandTrend() })
  fetchStub.on('GET', '/intelligence/anomalies', { body: anomalyReport() })
  fetchStub.on('GET', '/intelligence/insights', { body: insightsReport() })
  fetchStub.on('GET', '/intelligence/priorities', { body: prioritiesReport() })
  /*
   * Stage 7.4 added a fifth section to this page, for the TRAINED model rather than the
   * statistical forecaster these tests are about. Its four reads are stubbed here so that
   * every test in this file exercises the page as it actually renders; its own behaviour is
   * covered in `features/forecastPerformance/`, not here.
   */
  fetchStub.on('GET', '/analytics/daily', { body: modelPerformanceDaily() })
  fetchStub.on('GET', '/ml/demand-predictions', { body: modelPerformancePredictions() })
  fetchStub.on('GET', '/ml/prediction-distribution', { body: modelPerformanceDistribution() })
  fetchStub.on('GET', '/ml/forecast-accuracy', { body: modelPerformanceAccuracy() })
})

afterEach(() => {
  fetchStub.restore()
  clearStoredToken()
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

function renderPage() {
  return renderWithAuth([{ path: ROUTES.intelligence, element: <IntelligencePage /> }], {
    initialEntries: [ROUTES.intelligence],
  })
}

function requestsFor(fragment: string) {
  return fetchStub.calls.filter((call) => call.url.includes(fragment))
}

function urlOf(fragment: string) {
  const matches = requestsFor(fragment)
  return new URL(matches[matches.length - 1]!.url, 'http://localhost')
}

/* --- contract ----------------------------------------------------------------------------- */

describe('the request contract', () => {
  it('asks each endpoint at its documented path, scoped to the selected hotel', async () => {
    renderPage()
    await screen.findByText('Booking demand is increasing')

    const base = `/api/v1/hotels/${TEST_HOTEL.public_id}/intelligence`
    expect(urlOf('/forecast/occupancy').pathname).toBe(`${base}/forecast/occupancy`)
    expect(urlOf('/demand-trend').pathname).toBe(`${base}/demand-trend`)
    expect(urlOf('/intelligence/anomalies').pathname).toBe(`${base}/anomalies`)
    expect(urlOf('/intelligence/insights').pathname).toBe(`${base}/insights`)
  })

  it('uses GET and sends no body anywhere', async () => {
    renderPage()
    await screen.findByText('Booking demand is increasing')

    for (const call of fetchStub.calls.filter((c) => c.url.includes('/intelligence'))) {
      expect(call.method).toBe('GET')
      expect(call.body).toBeNull()
    }
  })

  it('sends exactly the documented parameters and no invented ones', async () => {
    renderPage()
    await screen.findByText('Booking demand is increasing')

    expect([...urlOf('/forecast/occupancy').searchParams.keys()].sort()).toEqual([
      'date_from',
      'date_to',
      'training_days',
    ])
    expect([...urlOf('/demand-trend').searchParams.keys()].sort()).toEqual([
      'date_from',
      'date_to',
    ])
    expect([...urlOf('/intelligence/anomalies').searchParams.keys()].sort()).toEqual([
      'date_from',
      'date_to',
    ])
    expect([...urlOf('/intelligence/insights').searchParams.keys()].sort()).toEqual([
      'date_from',
      'date_to',
      'horizon_days',
    ])
  })

  it('starts the horizon the day after the observation window ends', async () => {
    renderPage()
    await screen.findByText('Booking demand is increasing')

    // Today is 2026-09-12 in Europe/Athens. The window ends today; the horizon starts
    // tomorrow -- no gap, no overlap, which is what makes the window exactly the training
    // data.
    const windowParams = urlOf('/demand-trend').searchParams
    const horizonParams = urlOf('/forecast/occupancy').searchParams
    expect(windowParams.get('date_to')).toBe('2026-09-12')
    expect(horizonParams.get('date_from')).toBe('2026-09-13')
    // 90-day window, both bounds counted.
    expect(windowParams.get('date_from')).toBe('2026-06-15')
    // Default 7-day horizon.
    expect(horizonParams.get('date_to')).toBe('2026-09-19')
  })

  it('never asks for a span the routers would refuse', async () => {
    const user = userEvent.setup()
    renderPage()
    await screen.findByText('Booking demand is increasing')

    for (const [label, value] of [
      ['Observation window', '180'],
      ['Forecast horizon', '60'],
      ['Training history', '365'],
    ] as const) {
      await user.selectOptions(screen.getByLabelText(label), value)
    }

    await waitFor(() => {
      expect(urlOf('/forecast/occupancy').searchParams.get('training_days')).toBe('365')
    })
    for (const call of fetchStub.calls.filter((c) => c.url.includes('/intelligence'))) {
      const params = new URL(call.url, 'http://localhost').searchParams
      const training = params.get('training_days')
      const horizon = params.get('horizon_days')
      if (training !== null) {
        expect(Number(training)).toBeGreaterThanOrEqual(14)
        expect(Number(training)).toBeLessThanOrEqual(365)
      }
      if (horizon !== null) {
        expect(Number(horizon)).toBeLessThanOrEqual(90)
      }
    }
  })

  it('fetches the revenue forecast only once its tab is opened', async () => {
    const user = userEvent.setup()
    renderPage()
    await screen.findByText('Booking demand is increasing')

    expect(requestsFor('/forecast/revenue')).toHaveLength(0)

    await user.click(screen.getByRole('tab', { name: 'Revenue' }))
    await waitFor(() => {
      expect(requestsFor('/forecast/revenue')).toHaveLength(1)
    })
  })

  it('issues one request per endpoint, and none per point or row', async () => {
    renderPage()
    await screen.findByText('Booking demand is increasing')

    expect(requestsFor('/forecast/occupancy')).toHaveLength(1)
    expect(requestsFor('/demand-trend')).toHaveLength(1)
    expect(requestsFor('/intelligence/anomalies')).toHaveLength(1)
    expect(requestsFor('/intelligence/insights')).toHaveLength(1)
    expect(requestsFor('/intelligence/priorities')).toHaveLength(1)
    // auth/me, hotels, the four reads for the default tab, the attention list, and Stage
    // 7.4's four for the trained-model section. Eleven is a constant: it does not grow with
    // days, points or rows.
    expect(fetchStub.calls).toHaveLength(11)
    for (const path of [
      '/analytics/daily',
      '/ml/demand-predictions',
      '/ml/prediction-distribution',
      '/ml/forecast-accuracy',
    ]) {
      expect(requestsFor(path)).toHaveLength(1)
    }
  })
})

/* --- forecast ------------------------------------------------------------------------------ */

describe('the forecast', () => {
  it('shows the actual and the prediction as separate values, never combined', async () => {
    const user = userEvent.setup()
    renderPage()
    await screen.findByText('Booking demand is increasing')

    await user.click(screen.getByText('Show occupied room nights values'))
    const table = screen.getByRole('table', { name: /Occupied room nights by day/ })

    expect(
      within(table)
        .getAllByRole('columnheader')
        .map((h) => h.textContent),
    ).toEqual(['Date', 'On the books', 'Predicted', 'Method'])

    const row = within(table).getByRole('rowheader', { name: '13 Sept' }).closest('tr')!
    expect(within(row).getByText('10')).toBeInTheDocument()
    expect(within(row).getByText('2.5000')).toBeInTheDocument()
    // 10 + 2.5 and (10 + 2.5) / 2 are both absent: a confirmed reservation is never blended
    // with an estimate.
    expect(table.textContent).not.toContain('12.5')
    expect(table.textContent).not.toContain('6.25')
  })

  it('renders a null prediction as no prediction, not as zero', async () => {
    const user = userEvent.setup()
    renderPage()
    await screen.findByText('Booking demand is increasing')

    await user.click(screen.getByText('Show occupied room nights values'))
    const table = screen.getByRole('table', { name: /Occupied room nights by day/ })
    const row = within(table).getByRole('rowheader', { name: '14 Sept' }).closest('tr')!

    expect(within(row).getByText('No prediction')).toBeInTheDocument()
    expect(within(row).getByText('insufficient_data')).toBeInTheDocument()
    // The on-the-books figure is still a fact and is still shown.
    expect(within(row).getByText('8')).toBeInTheDocument()
  })

  it('keeps the server’s own decimal scale in the table', async () => {
    const user = userEvent.setup()
    renderPage()
    await screen.findByText('Booking demand is increasing')

    await user.click(screen.getByText('Show occupied room nights values'))
    // `2.5000`, not `2.5` -- the string is printed, not round-tripped through a float.
    expect(screen.getByText('2.5000')).toBeInTheDocument()
  })

  it('names the interval by the level the server stated, not as model confidence', async () => {
    renderPage()
    await screen.findByText('Booking demand is increasing')

    const chart = await screen.findByRole('img', { name: 'Occupied room nights forecast' })
    expect(chart).toHaveAccessibleDescription(/the 95\.0% prediction interval/)
    expect(chart).not.toHaveAccessibleDescription(/confidence/)
    expect(chart).toHaveAccessibleDescription(/never combined/)
    expect(chart).toHaveAccessibleDescription(/1 of 3 days have no prediction/)
  })

  it('reports the training window that produced it', async () => {
    renderPage()
    await screen.findByText('Booking demand is increasing')

    expect(await screen.findByText(/Trained on 90 days of history/)).toBeInTheDocument()
    expect(screen.getAllByText(/seasonal-naive-dow-median v1\.0\.0/).length).toBeGreaterThan(0)
  })

  it('names the method on one caption line, its explanation behind a disclosure (polish pass P5)', async () => {
    renderPage()
    await screen.findByText('Booking demand is increasing')

    const lines = screen.getAllByText(
      (_, element) =>
        element?.tagName === 'P' && element.textContent === 'Method: seasonal-naive-dow-median v1.0.0',
    )
    const summaries = screen.getAllByText('How this is computed')
    expect(lines.length).toBeGreaterThan(0)
    // One disclosure per caption, and each is a native one: keyboard-operable, announced.
    expect(summaries).toHaveLength(lines.length)
    for (const summary of summaries) {
      expect(summary.tagName).toBe('SUMMARY')
      expect(summary.parentElement?.tagName).toBe('DETAILS')
    }
  })

  it('keeps every word of the server’s methodology, inside the disclosure', async () => {
    renderPage()
    await screen.findByText('Booking demand is increasing')

    const explanations = screen.getAllByText('Day-of-week seasonal median over the training window.')
    expect(explanations.length).toBeGreaterThan(0)
    for (const explanation of explanations) {
      expect(explanation.closest('details')).not.toBeNull()
    }
  })

  it('keeps currencies apart and never converts one into another', async () => {
    const user = userEvent.setup()
    fetchStub.on('GET', '/forecast/revenue', {
      body: revenueForecast({
        is_multi_currency: true,
        currencies: [
          { currency: 'EUR', points: revenueForecast().currencies[0]!.points },
          {
            currency: 'GBP',
            points: [
              {
                date: '2026-09-13',
                on_the_books_room_revenue: '400.00',
                predicted_room_revenue: '120.00',
                interval_lower: '0.00',
                interval_upper: '300.00',
                confidence_level: '0.95',
                method: 'seasonal_dow_median',
                observations: 20,
              },
            ],
          },
        ],
      }),
    })
    renderPage()
    await screen.findByText('Booking demand is increasing')
    await user.click(screen.getByRole('tab', { name: 'Revenue' }))

    expect(await screen.findByRole('heading', { level: 3, name: 'EUR' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 3, name: 'GBP' })).toBeInTheDocument()
    expect(screen.getByText(/never converted or combined/)).toBeInTheDocument()
    // Two charts, one per currency -- not one chart of a summed series.
    expect(screen.getByRole('img', { name: 'Room revenue (EUR) forecast' })).toBeInTheDocument()
    expect(screen.getByRole('img', { name: 'Room revenue (GBP) forecast' })).toBeInTheDocument()
  })

  it('says so honestly when there is no revenue history to forecast', async () => {
    const user = userEvent.setup()
    fetchStub.on('GET', '/forecast/revenue', { body: revenueForecast({ currencies: [] }) })
    renderPage()
    await screen.findByText('Booking demand is increasing')
    await user.click(screen.getByRole('tab', { name: 'Revenue' }))

    expect(await screen.findByText('No revenue history to forecast from')).toBeInTheDocument()
    expect(screen.getByText(/absent rather than predicted at zero/)).toBeInTheDocument()
  })
})

/* --- stay-date observation ------------------------------------------------------------------ */

/**
 * A hotel with no declared observation period over the training window: the server observed
 * no day, so every point is `insufficient_data` with a null prediction.
 */
function unobservedForecast(): OccupancyForecast {
  const base = occupancyForecast()
  return occupancyForecast({
    training_window: { ...base.training_window, observations: 0 },
    points: base.points.map((point) => ({
      ...point,
      predicted_room_nights: null,
      predicted_occupancy_rate: null,
      interval_lower: null,
      interval_upper: null,
      confidence_level: null,
      method: 'insufficient_data' as const,
      observations: 0,
      capacity_clamped: false,
    })),
  })
}

describe('stay-date observation', () => {
  it('says why there is no prediction when no observation period covers the history', async () => {
    fetchStub.on('GET', '/forecast/occupancy', { body: unobservedForecast() })
    renderPage()

    const note = await screen.findByText(
      /No prediction — no observation period has been declared for the history this forecast trains on/,
    )
    expect(note).toHaveAttribute('role', 'status')
    expect(note.textContent).toContain('Those days are unknown, not zero.')
    expect(screen.getByText(/from 0 observed days/)).toBeInTheDocument()
  })

  it('shows no such note when the training window was observed', async () => {
    renderPage()
    await screen.findByText('Booking demand is increasing')

    expect(await screen.findByText(/from 90 observed days/)).toBeInTheDocument()
    expect(screen.queryByText(/no observation period has been declared/)).not.toBeInTheDocument()
  })

  it('displays no forecast value it was not given', async () => {
    const user = userEvent.setup()
    fetchStub.on('GET', '/forecast/occupancy', { body: unobservedForecast() })
    renderPage()
    await screen.findByText(/no observation period has been declared/)

    await user.click(screen.getByText('Show occupied room nights values'))
    const table = screen.getByRole('table', { name: /Occupied room nights by day/ })
    expect(within(table).getAllByText('No prediction')).toHaveLength(3)
    // The on-the-books facts are still there; no prediction is, not even a zero.
    expect(table.textContent).not.toContain('0.0000')
    const chart = screen.getByRole('img', { name: 'Occupied room nights forecast' })
    expect(chart).toHaveAccessibleDescription(/3 of 3 days have no prediction/)
  })

  it('renders an observed zero as zero, not as no prediction', async () => {
    const user = userEvent.setup()
    const base = occupancyForecast()
    const zero = {
      ...base.points[0]!,
      predicted_room_nights: '0.0000',
      predicted_occupancy_rate: '0.0000',
      interval_lower: '0.0000',
      interval_upper: '0.0000',
    }
    fetchStub.on('GET', '/forecast/occupancy', {
      body: occupancyForecast({ points: [zero, ...base.points.slice(1)] }),
    })
    renderPage()
    await screen.findByText('Booking demand is increasing')

    await user.click(screen.getByText('Show occupied room nights values'))
    const table = screen.getByRole('table', { name: /Occupied room nights by day/ })
    const row = within(table).getByRole('rowheader', { name: '13 Sept' }).closest('tr')!
    expect(within(row).getAllByText('0.0000').length).toBeGreaterThan(0)
    expect(within(row).queryByText('No prediction')).not.toBeInTheDocument()
  })

  it('tells revenue that is unknown apart from a currency never traded', async () => {
    const user = userEvent.setup()
    const base = revenueForecast()
    fetchStub.on('GET', '/forecast/revenue', {
      body: revenueForecast({
        currencies: [],
        is_multi_currency: false,
        training_window: { ...base.training_window, observations: 0 },
      }),
    })
    renderPage()
    await screen.findByText('Booking demand is increasing')
    await user.click(screen.getByRole('tab', { name: 'Revenue' }))

    expect(
      await screen.findByText('No prediction — no observation period has been declared'),
    ).toBeInTheDocument()
    expect(screen.getByText(/room revenue on those days is unknown rather than zero/)).toBeInTheDocument()
    expect(screen.queryByText('No revenue history to forecast from')).not.toBeInTheDocument()
  })

  it('names a stay-date metric with no observed day as unknown, not as a short window', async () => {
    fetchStub.on('GET', '/intelligence/anomalies', {
      body: anomalyReport({
        anomalies: [],
        metrics_not_assessed: [
          { metric: 'bookings_created', reason: 'no_variation', observations: 90 },
          { metric: 'occupied_room_nights', reason: 'too_few_observations', observations: 0 },
          { metric: 'room_revenue[EUR]', reason: 'too_few_observations', observations: 0 },
        ],
      }),
    })
    renderPage()

    const region = await screen.findByRole('region', { name: 'Anomalies' })
    await within(region).findByText('Anomalies could not be assessed in this window')
    expect(
      within(region).getAllByText(/no day in the window lies inside a declared observation period/),
    ).toHaveLength(2)
    expect(within(region).queryByText(/\(0 days observed\)/)).not.toBeInTheDocument()
    // The booking-intake metric keeps its own reason, with its calendar-day count.
    expect(within(region).getByText(/no usual spread to judge a day against \(90 days/)).toBeInTheDocument()
  })
})

/* --- trend, anomalies, findings ------------------------------------------------------------- */

describe('the demand trend', () => {
  it('shows the server’s verdict with the medians it was computed from', async () => {
    renderPage()

    const verdict = await screen.findByText('Increasing')
    const summary = verdict.closest('div')!
    expect(within(summary).getByText('bookings_created')).toBeInTheDocument()
    expect(within(summary).getByText('1.5000')).toBeInTheDocument()
    // The medians the verdict was computed from, so it can be checked rather than trusted.
    expect(within(summary).getByText('2')).toBeInTheDocument()
    expect(within(summary).getByText('5')).toBeInTheDocument()
    expect(within(summary).getByText('0.10')).toBeInTheDocument()
  })

  it('explains an undefined relative change rather than printing a dash', async () => {
    fetchStub.on('GET', '/demand-trend', {
      body: demandTrend({
        direction: 'stable',
        earlier_median: '0',
        recent_median: '0',
        relative_change: null,
      }),
    })
    renderPage()

    expect(await screen.findByText('Stable')).toBeInTheDocument()
    expect(screen.getByText(/the earlier half’s median was zero/)).toBeInTheDocument()
  })

  it('renders insufficient data as its own state, not as stable', async () => {
    fetchStub.on('GET', '/demand-trend', {
      body: demandTrend({
        direction: 'insufficient_data',
        earlier_median: null,
        recent_median: null,
        relative_change: null,
      }),
    })
    renderPage()

    expect(await screen.findByText('Not enough data')).toBeInTheDocument()
    expect(screen.queryByText('Stable')).not.toBeInTheDocument()
  })

  it('renders a window with no bookings at all as no activity, not as stable', async () => {
    fetchStub.on('GET', '/demand-trend', {
      body: demandTrend({
        direction: 'no_activity',
        earlier_median: '0',
        recent_median: '0',
        relative_change: null,
      }),
    })
    renderPage()

    expect(await screen.findByText('No booking activity')).toBeInTheDocument()
    expect(screen.getByText(/No booking was taken on any day of the observation window/)).toBeInTheDocument()
    expect(screen.queryByText('Stable')).not.toBeInTheDocument()
  })

  it('renders bookings too sparse for the medians as their own state, not as stable', async () => {
    fetchStub.on('GET', '/demand-trend', {
      body: demandTrend({
        direction: 'sparse_activity',
        earlier_median: '0',
        recent_median: '0',
        relative_change: null,
      }),
    })
    renderPage()

    expect(await screen.findByText('Too sparse to judge')).toBeInTheDocument()
    expect(screen.getByText(/Bookings were taken, but on more than half the days/)).toBeInTheDocument()
    expect(screen.queryByText('Stable')).not.toBeInTheDocument()
    expect(screen.queryByText('No booking activity')).not.toBeInTheDocument()
  })
})

describe('anomalies', () => {
  it('shows the statistical basis for every flag', async () => {
    renderPage()
    await screen.findByText('Booking demand is increasing')

    const table = screen.getByRole('table', { name: /flagged as unusual/ })
    expect(
      within(table)
        .getAllByRole('columnheader')
        .map((h) => h.textContent),
    ).toEqual([
      'Date',
      'Metric',
      'Direction',
      'Value',
      'Window median',
      'MAD',
      'Modified z-score',
      'Threshold',
    ])
    expect(within(table).getByText('5.3960')).toBeInTheDocument()
    expect(within(table).getByText('3.5')).toBeInTheDocument()
  })

  it('states direction in words, not by colour alone', async () => {
    renderPage()
    await screen.findByText('Booking demand is increasing')

    expect(screen.getByText('Above normal')).toBeInTheDocument()
  })

  it('invents no severity, because the contract has none', async () => {
    renderPage()
    await screen.findByText('Booking demand is increasing')

    const table = screen.getByRole('table', { name: /flagged as unusual/ })
    expect(table.textContent).not.toMatch(/critical|severe|high risk/i)
  })

  it('says nothing was unusual when every scanned metric was assessed', async () => {
    fetchStub.on('GET', '/intelligence/anomalies', { body: anomalyReport({ anomalies: [] }) })
    renderPage()

    expect(
      await screen.findByText('Nothing unusual in the metrics that could be assessed'),
    ).toBeInTheDocument()
    expect(screen.getByText(/3 metrics were assessed/)).toBeInTheDocument()
    expect(screen.getByText(/room_revenue\[EUR\]/)).toBeInTheDocument()
    expect(screen.queryByText('Could not be assessed')).not.toBeInTheDocument()
  })

  it('never calls an unassessable scan "nothing unusual"', async () => {
    // The demo's shape: every metric has a median absolute deviation of zero.
    fetchStub.on('GET', '/intelligence/anomalies', {
      body: anomalyReport({
        anomalies: [],
        metrics_not_assessed: [
          { metric: 'bookings_created', reason: 'no_variation', observations: 90 },
          { metric: 'occupied_room_nights', reason: 'no_variation', observations: 90 },
          { metric: 'room_revenue[EUR]', reason: 'too_few_observations', observations: 3 },
        ],
      }),
    })
    renderPage()

    const region = await screen.findByRole('region', { name: 'Anomalies' })
    expect(
      await within(region).findByText('Anomalies could not be assessed in this window'),
    ).toBeInTheDocument()
    expect(within(region).queryByText(/Nothing unusual/)).not.toBeInTheDocument()
    expect(within(region).getByText(/not a finding that nothing was unusual/)).toBeInTheDocument()
    // Each metric is named with the server's reason, in words: two share one reason.
    expect(within(region).getAllByText(/no usual spread to judge a day against/)).toHaveLength(2)
    expect(within(region).getAllByText(/too few days in the window/)).toHaveLength(1)
  })

  it('limits "nothing unusual" to the metrics that were assessed, and names the rest', async () => {
    fetchStub.on('GET', '/intelligence/anomalies', {
      body: anomalyReport({
        anomalies: [],
        metrics_not_assessed: [
          { metric: 'bookings_created', reason: 'no_variation', observations: 90 },
        ],
      }),
    })
    renderPage()

    const region = await screen.findByRole('region', { name: 'Anomalies' })
    expect(
      await within(region).findByText('Nothing unusual in the metrics that could be assessed'),
    ).toBeInTheDocument()
    const summary = within(region).getByText(/2 metrics were assessed/)
    expect(summary.textContent).toContain('occupied_room_nights')
    expect(summary.textContent).not.toContain('bookings_created')
    const note = within(region).getByRole('note')
    expect(within(note).getByText('bookings_created')).toBeInTheDocument()
  })

  it('still names unassessed metrics beside flagged days', async () => {
    fetchStub.on('GET', '/intelligence/anomalies', {
      body: anomalyReport({
        metrics_not_assessed: [
          { metric: 'bookings_created', reason: 'no_variation', observations: 90 },
        ],
      }),
    })
    renderPage()

    const region = await screen.findByRole('region', { name: 'Anomalies' })
    expect(await within(region).findByText('Above normal')).toBeInTheDocument()
    expect(within(region).getByText('Could not be assessed')).toBeInTheDocument()
  })

  it('treats an answer without metrics_not_assessed as malformed', async () => {
    const { metrics_not_assessed: _omitted, ...legacy } = anomalyReport({ anomalies: [] })
    fetchStub.on('GET', '/intelligence/anomalies', { body: legacy })
    renderPage()

    const region = await screen.findByRole('region', { name: 'Anomalies' })
    expect(await within(region).findByText('Unexpected response')).toBeInTheDocument()
    expect(within(region).queryByText(/Nothing unusual/)).not.toBeInTheDocument()
  })
})

/* --- the attention list (Stage 7.12) -------------------------------------------------------- */

describe('the attention list', () => {
  it('asks the existing priorities route with the observation window, by GET only', async () => {
    renderPage()
    await screen.findByRole('heading', { name: 'Attention list' })
    await waitFor(() => expect(requestsFor('/intelligence/priorities')).not.toHaveLength(0))

    const url = urlOf('/intelligence/priorities')
    expect(url.pathname).toBe(`/api/v1/hotels/${TEST_HOTEL.public_id}/intelligence/priorities`)
    // The page's default observation window: the 90 days ending today (pinned to 12 Sep).
    expect(url.searchParams.get('date_from')).toBe('2026-06-15')
    expect(url.searchParams.get('date_to')).toBe('2026-09-12')
    for (const call of requestsFor('/intelligence/priorities')) {
      expect(call.method).toBe('GET')
    }
  })

  it('shows every item in the server’s order with its rank, kind, sentences and figures', async () => {
    renderPage()

    const region = await screen.findByRole('region', { name: 'Attention list' })
    const items = await within(region).findAllByRole('listitem')
    expect(items).toHaveLength(2)
    expect(within(items[0]!).getByText('Upcoming peak day')).toBeInTheDocument()
    expect(within(items[0]!).getByText('Rank 1')).toBeInTheDocument()
    expect(within(items[0]!).getByText(/ranks 1 of 14 upcoming days/)).toBeInTheDocument()
    expect(within(items[0]!).getByText('predicted_room_nights')).toBeInTheDocument()
    expect(within(items[0]!).getByText('A forecast, not a booking.')).toBeInTheDocument()
    expect(within(items[1]!).getByText('Observed anomaly')).toBeInTheDocument()
    expect(within(items[1]!).getByText('Rank 2')).toBeInTheDocument()
    expect(within(items[1]!).getByText('The threshold is 3.5.')).toBeInTheDocument()
    expect(within(region).getByText(/insight_ranking_v1/)).toBeInTheDocument()
  })

  it('offers nothing to act on: it is read-only', async () => {
    renderPage()

    const region = await screen.findByRole('region', { name: 'Attention list' })
    await within(region).findAllByRole('listitem')
    expect(within(region).queryByRole('button')).not.toBeInTheDocument()
    expect(within(region).queryByRole('link')).not.toBeInTheDocument()
    expect(region.textContent).not.toMatch(/recommend/i)
  })

  it('renders an empty list as a result, not a failure', async () => {
    fetchStub.on('GET', '/intelligence/priorities', { body: prioritiesReport({ items: [] }) })
    renderPage()

    const region = await screen.findByRole('region', { name: 'Attention list' })
    expect(
      await within(region).findByText('Nothing on the attention list for this window'),
    ).toBeInTheDocument()
  })

  it('renders its own failure without taking the page down', async () => {
    fetchStub.on('GET', '/intelligence/priorities', {
      status: 500,
      body: errorBody('INTERNAL_ERROR', 'Backend detail that must not be shown.'),
    })
    renderPage()

    const region = await screen.findByRole('region', { name: 'Attention list' })
    expect(
      await within(region).findByText('Intelligence is temporarily unavailable'),
    ).toBeInTheDocument()
    expect(document.body.textContent).not.toContain('Backend detail that must not be shown.')
    // The rest of the page still renders.
    expect(screen.getByText('Booking demand is increasing')).toBeInTheDocument()
  })
})

describe('findings', () => {
  it('renders the server’s explanation and supporting numbers', async () => {
    renderPage()

    expect(await screen.findByText('Booking demand is increasing')).toBeInTheDocument()
    expect(
      screen.getByText('Median bookings taken per day moved from 2 to 5.'),
    ).toBeInTheDocument()
    expect(screen.getByText('Warning')).toBeInTheDocument()
    // 0.95 is the level of the forecast's prediction interval. It says nothing about how
    // reliable the model is, so it is never called "model confidence".
    const findings = screen.getByRole('region', { name: 'Findings' })
    expect(within(findings).getByText('95.0% prediction interval')).toBeInTheDocument()
    expect(screen.queryByText(/model confidence/i)).not.toBeInTheDocument()
  })

  it('formats a monetary supporting metric in its own currency', async () => {
    renderPage()
    await screen.findByText('Booking demand is increasing')

    // `currencyDisplay: 'code'`, and Intl's separator is a non-breaking space.
    expect(screen.getByText(/EUR\s1,200\.00/)).toBeInTheDocument()
  })

  it('does not present the findings as generated text', async () => {
    renderPage()
    await screen.findByText('Booking demand is increasing')

    expect(screen.getByText(/the same data always produces the same sentence/i)).toBeInTheDocument()
    expect(document.body.textContent).not.toMatch(/AI[- ]generated|AI predicts|powered by AI/i)
  })

  it('renders an empty result as a result, not a failure', async () => {
    fetchStub.on('GET', '/intelligence/insights', { body: insightsReport({ insights: [] }) })
    renderPage()

    expect(await screen.findByText('No findings for this window')).toBeInTheDocument()
    expect(screen.getByText(/This is a result, not a failure to analyse/)).toBeInTheDocument()
  })
})

/* --- failures ------------------------------------------------------------------------------- */

describe('failures', () => {
  it.each([
    [404, 'NOT_FOUND', 'Intelligence is not available for this property'],
    [500, 'INTERNAL_ERROR', 'Intelligence is temporarily unavailable'],
    [422, 'VALIDATION_ERROR', 'That request could not be processed'],
    [429, 'RATE_LIMITED', 'Too many requests'],
  ])('renders a %s distinctly', async (status, code, title) => {
    fetchStub.on('GET', '/intelligence/anomalies', {
      status,
      body: errorBody(code, 'Backend detail that must not be shown.'),
    })
    renderPage()

    expect(await screen.findByText(title)).toBeInTheDocument()
    expect(document.body.textContent).not.toContain('Backend detail that must not be shown.')
  })

  it('renders a network failure distinctly', async () => {
    fetchStub.on('GET', '/intelligence/anomalies', { networkError: true })
    renderPage()

    // Scoped to the anomalies section: Stage 7.4's trained-model section renders its own
    // failures independently, so the page can legitimately show this copy more than once.
    const anomalies = await screen.findByRole('region', { name: 'Anomalies' })
    expect(within(anomalies).getByText('Could not reach the server')).toBeInTheDocument()
  })

  it('treats a malformed 200 as a failure, not as an empty result', async () => {
    fetchStub.on('GET', '/intelligence/anomalies', { body: { anomalies: 'nope' } })
    renderPage()

    expect(await screen.findByText('Unexpected response')).toBeInTheDocument()
    expect(screen.queryByText(/Nothing unusual/)).not.toBeInTheDocument()
  })

  it('lets one endpoint fail without blanking the others', async () => {
    fetchStub.on('GET', '/intelligence/anomalies', { networkError: true })
    renderPage()

    const anomalies = await screen.findByRole('region', { name: 'Anomalies' })
    expect(within(anomalies).getByText('Could not reach the server')).toBeInTheDocument()
    // The trend and the findings arrived and are still shown.
    expect(screen.getByText('Increasing')).toBeInTheDocument()
    expect(screen.getByText('Booking demand is increasing')).toBeInTheDocument()
  })

  it('never leaks a backend internal on a 500', async () => {
    fetchStub.on('GET', '/intelligence/insights', {
      status: 500,
      body: errorBody(
        'INTERNAL',
        'psycopg.errors.UndefinedTable: relation "daily_hotel_metrics" does not exist',
      ),
    })
    renderPage()
    await screen.findByText('Increasing')

    for (const leak of ['psycopg', 'UndefinedTable', 'daily_hotel_metrics', 'relation']) {
      expect(document.body.textContent ?? '').not.toContain(leak)
    }
  })
})

/* --- safety and accessibility ---------------------------------------------------------------- */

describe('safety', () => {
  const PAYLOAD = '<img src=x onerror="document.title=\'pwned\'">'

  it('renders markup from every server-supplied string as text', async () => {
    fetchStub.on('GET', '/intelligence/anomalies', {
      body: anomalyReport({
        metrics_scanned: [PAYLOAD],
        anomalies: [
          {
            metric: PAYLOAD,
            date: '2026-08-14',
            value: '16',
            median: '4',
            median_absolute_deviation: '1.5',
            modified_z_score: '5.3960',
            threshold: '3.5',
            direction: 'above',
          },
        ],
      }),
    })
    fetchStub.on('GET', '/intelligence/insights', {
      body: insightsReport({
        insights: [
          {
            type: PAYLOAD,
            severity: 'info',
            title: PAYLOAD,
            explanation: PAYLOAD,
            supporting_metrics: [{ name: PAYLOAD, value: PAYLOAD }],
            date_from: '2026-08-14',
            date_to: '2026-08-14',
            confidence: null,
          },
        ],
      }),
    })
    renderPage()

    expect(await screen.findAllByText(PAYLOAD, { exact: false })).not.toHaveLength(0)
    expect(document.querySelector('img[src="x"]')).toBeNull()
    expect(document.title).not.toBe('pwned')
    expect(document.body.innerHTML).toContain('&lt;img')
  })

  it('renders markup in model metadata as text', async () => {
    fetchStub.on('GET', '/demand-trend', {
      body: demandTrend({
        model: { ...MODEL, methodology: PAYLOAD, model_name: PAYLOAD },
        metric: PAYLOAD,
      }),
    })
    renderPage()

    expect(await screen.findAllByText(PAYLOAD, { exact: false })).not.toHaveLength(0)
    expect(document.querySelector('img[src="x"]')).toBeNull()
    expect(document.title).not.toBe('pwned')
  })

  it('puts no credential in the page and none in a URL', async () => {
    renderPage()
    await screen.findByText('Booking demand is increasing')

    expect(document.body.innerHTML).not.toContain(TEST_TOKEN)
    for (const call of fetchStub.calls) {
      expect(call.url).not.toContain(TEST_TOKEN)
      expect(call.url).not.toContain('token')
    }
  })

  it('sends the public hotel identifier and never an internal one', async () => {
    renderPage()
    await screen.findByText('Booking demand is increasing')

    for (const call of requestsFor('/intelligence')) {
      const path = new URL(call.url, 'http://localhost').pathname
      expect(path).toContain(TEST_HOTEL.public_id)
      // A bare integer between the hotel segment and intelligence would be an internal key.
      expect(path).not.toMatch(/\/hotels\/\d+\//)
    }
  })
})

describe('accessibility', () => {
  it('gives every chart an accessible name and a described alternative', async () => {
    renderPage()

    const chart = await screen.findByRole('img', { name: 'Occupied room nights forecast' })
    expect(chart).toHaveAccessibleDescription()
    expect(screen.getByText('Show occupied room nights values')).toBeInTheDocument()
  })

  it('labels every control', async () => {
    renderPage()
    await screen.findByText('Booking demand is increasing')

    for (const label of ['Observation window', 'Forecast horizon', 'Training history']) {
      expect(screen.getByLabelText(label)).toBeInTheDocument()
    }
    /*
     * Every control is labelled, by an `id`/`for` pair OR by being wrapped in its own
     * `<label>`. The second form was added with Stage 7.4's period selector, which is the
     * shared `PeriodSelector` this application already uses on the analytics screen: it wraps
     * each radio in its label, which is equally associative and needs no id. Requiring an id
     * would have failed valid markup rather than catching an unlabelled control.
     */
    const controls = document.querySelectorAll(
      'select:not([id]), input:not([id]):not([type=hidden]), textarea:not([id])',
    )
    for (const control of controls) {
      expect(control.closest('label')).not.toBeNull()
    }
  })

  it('exposes the forecast metric selector as a real tab list', async () => {
    const user = userEvent.setup()
    renderPage()
    await screen.findByText('Booking demand is increasing')

    expect(screen.getByRole('tab', { name: 'Occupancy' })).toHaveAttribute(
      'aria-selected',
      'true',
    )
    await user.click(screen.getByRole('tab', { name: 'Revenue' }))
    expect(screen.getByRole('tab', { name: 'Revenue' })).toHaveAttribute('aria-selected', 'true')
    expect(screen.getByRole('tabpanel')).toBeInTheDocument()
  })

  it('keeps a sane heading hierarchy', async () => {
    renderPage()
    await screen.findByText('Booking demand is increasing')

    expect(screen.getByRole('heading', { level: 1, name: 'Forecasting' })).toBeInTheDocument()
    expect(
      screen.getAllByRole('heading', { level: 2 }).map((h) => h.textContent),
    ).toEqual([
      'Forecast',
      'Booking demand',
      'Anomalies',
      'Attention list',
      'Findings',
      // Stage 7.4. Last, and at the same level as its siblings: it is a peer section of this
      // page rather than a sub-part of the findings above it.
      'Trained model — measured performance',
    ])
  })

  it('uses no positive tabindex', async () => {
    renderPage()
    await screen.findByText('Booking demand is increasing')

    expect(
      document.querySelectorAll('[tabindex]:not([tabindex="-1"]):not([tabindex="0"])'),
    ).toHaveLength(0)
  })
})

describe('the compact layout', () => {
  it('renders anomaly cards instead of a table at phone width, losing no figure', async () => {
    vi.stubGlobal(
      'matchMedia',
      vi.fn().mockReturnValue({
        matches: true,
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
      }),
    )
    renderPage()
    await screen.findByText('Booking demand is increasing')

    expect(
      screen.queryByRole('table', { name: /flagged as unusual/ }),
    ).not.toBeInTheDocument()
    const card = screen.getByText('Above normal').closest('li')!
    // The statistical basis survives the narrow layout.
    expect(within(card).getByText('5.3960')).toBeInTheDocument()
    expect(within(card).getByText('3.5')).toBeInTheDocument()
    expect(within(card).getByText('1.5')).toBeInTheDocument()
    expect(within(card).getByText('16')).toBeInTheDocument()
  })
})

/* --- accessibility (A4) ------------------------------------------------------------------ */

describe('accessibility (A4)', () => {
  it('the forecast, trend, anomaly, insight and attention sections have no axe violations', async () => {
    renderPage()
    await screen.findByText('Booking demand is increasing')

    await expectNoAxeViolations()
  })

  it('the revenue tab has no axe violations', async () => {
    const user = userEvent.setup()
    renderPage()
    await screen.findByText('Booking demand is increasing')
    await user.click(screen.getByRole('tab', { name: 'Revenue' }))

    await expectNoAxeViolations()
  })

  it('the compact anomaly cards have no axe violations', async () => {
    stubCompactViewport()
    renderPage()
    await screen.findByText('Booking demand is increasing')

    await expectNoAxeViolations()
  })

  it('the loading state has no axe violations', async () => {
    renderPage()

    await expectNoAxeViolations()
  })
})
