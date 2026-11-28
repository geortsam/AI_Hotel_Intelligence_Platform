import { act, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { TrendChart, type TrendPoint } from '@/features/dashboard/TrendChart'
import { ForecastChart, type ForecastChartPoint } from '@/features/intelligence/ForecastChart'

const POINTS = [
  { date: '2026-11-01', value: 10 },
  { date: '2026-11-02', value: 20 },
  { date: '2026-11-03', value: 15 },
]

function renderChart(points: readonly TrendPoint[] = POINTS) {
  return render(
    <TrendChart
      metric="Occupancy"
      points={points}
      formatValue={(value) => `${value}%`}
      unit="%"
      emptyMessage="No data"
    />,
  )
}

/** Twelve consecutive days, enough for the axis to drop labels. */
const TWELVE_DAYS: TrendPoint[] = Array.from({ length: 12 }, (_, index) => ({
  date: `2026-11-${String(index + 1).padStart(2, '0')}`,
  value: 10 + index,
}))

const FORECAST: ForecastChartPoint[] = ['2026-11-01', '2026-11-02', '2026-11-03'].map((date, index) => ({
  date,
  actual: 4 + index,
  actualLabel: String(4 + index),
  predicted: 6 + index,
  predictedLabel: String(6 + index),
  lower: 5 + index,
  upper: 7 + index,
  method: 'seasonal-naive-dow-median',
}))

function renderForecast() {
  return render(
    <ForecastChart
      metric="Occupied room nights"
      points={FORECAST}
      formatTick={(value) => String(value)}
      unit="room nights"
      confidenceLabel="95%"
      emptyMessage="No forecast"
    />,
  )
}

/** A ResizeObserver whose callbacks a test can fire, as a browser does when a box resizes. */
function stubResizeObserver(): { resize: () => void } {
  const callbacks: Array<() => void> = []
  vi.stubGlobal(
    'ResizeObserver',
    class {
      constructor(callback: () => void) {
        callbacks.push(callback)
      }
      observe() {}
      disconnect() {}
    },
  )
  return {
    resize: () => {
      act(() => {
        for (const callback of callbacks) {
          callback()
        }
      })
    },
  }
}

/** The x-axis date labels (`4 Nov`), not the value ticks (`10%`). */
function dateLabels(chart: HTMLElement): string[] {
  return Array.from(chart.querySelectorAll('text'))
    .map((text) => text.textContent ?? '')
    .filter((text) => /^\d{1,2} [A-Z][a-z]{2}$/.test(text))
}

/** The drawn line: every segment has `pathLength="1"`, so the draw-in needs no measuring. */
function linePath(chart: HTMLElement): SVGPathElement {
  const paths = Array.from(chart.querySelectorAll('path')).filter((path) => path.getAttribute('pathLength') === '1')
  expect(paths).toHaveLength(1)
  return paths[0]!
}

/** The shaded area under the line, filled with the chart's own gradient. */
function areaPath(chart: HTMLElement): SVGPathElement {
  const paths = Array.from(chart.querySelectorAll('path')).filter((path) =>
    (path.getAttribute('fill') ?? '').startsWith('url(#'),
  )
  expect(paths).toHaveLength(1)
  return paths[0]!
}

describe('a chart draws at the width of its own box', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
    vi.restoreAllMocks()
  })

  it('falls back to 720 units where nothing can be measured, as in jsdom', () => {
    renderChart()
    expect(screen.getByRole('img', { name: 'Occupancy trend' })).toHaveAttribute('viewBox', '0 0 720 220')
  })

  it('uses the measured width, so one unit is one pixel and the labels keep their size', () => {
    vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(312)
    vi.stubGlobal(
      'ResizeObserver',
      class {
        observe() {}
        disconnect() {}
      },
    )
    renderChart()
    expect(screen.getByRole('img', { name: 'Occupancy trend' })).toHaveAttribute('viewBox', '0 0 312 220')
  })

  it('never draws narrower than the stylesheet minimum, below which the card scrolls', () => {
    vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(150)
    renderChart()
    expect(screen.getByRole('img', { name: 'Occupancy trend' })).toHaveAttribute('viewBox', '0 0 280 220')
  })

  it('follows a resize of its box, not only the first measurement', () => {
    let width = 312
    vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockImplementation(() => width)
    const observer = stubResizeObserver()
    renderChart()
    const chart = screen.getByRole('img', { name: 'Occupancy trend' })
    expect(chart).toHaveAttribute('viewBox', '0 0 312 220')

    width = 540
    observer.resize()
    expect(chart).toHaveAttribute('viewBox', '0 0 540 220')
  })

  it('keeps the drawn line mounted through a resize, so its draw-in does not replay', () => {
    let width = 312
    vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockImplementation(() => width)
    const observer = stubResizeObserver()
    renderChart()
    const chart = screen.getByRole('img', { name: 'Occupancy trend' })
    const before = linePath(chart)
    const geometry = before.getAttribute('d')

    width = 540
    observer.resize()
    const after = linePath(chart)
    expect(after.getAttribute('d')).not.toBe(geometry)
    expect(after).toBe(before)
  })

  it('keeps the shaded area mounted through a resize as well', () => {
    let width = 312
    vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockImplementation(() => width)
    const observer = stubResizeObserver()
    renderChart()
    const chart = screen.getByRole('img', { name: 'Occupancy trend' })
    const before = areaPath(chart)
    const geometry = before.getAttribute('d')

    width = 540
    observer.resize()
    const after = areaPath(chart)
    expect(after.getAttribute('d')).not.toBe(geometry)
    expect(after).toBe(before)
  })

  it('spaces the date labels by the plot width: fewer in a narrow box, at most six apart', () => {
    // 720 units: a 640-unit plot has room for six labels, so every second day plus the last.
    const wide = renderChart(TWELVE_DAYS)
    expect(dateLabels(screen.getByRole('img', { name: 'Occupancy trend' }))).toEqual([
      '1 Nov',
      '3 Nov',
      '5 Nov',
      '7 Nov',
      '9 Nov',
      '11 Nov',
      '12 Nov',
    ])
    wide.unmount()

    // 280 units: a 200-unit plot has room for two, 72 units apart, so every sixth day plus the last.
    vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(280)
    renderChart(TWELVE_DAYS)
    expect(dateLabels(screen.getByRole('img', { name: 'Occupancy trend' }))).toEqual(['1 Nov', '7 Nov', '12 Nov'])
  })

  it('draws the forecast chart at the measured width too, and never below the minimum', () => {
    let width = 312
    vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockImplementation(() => width)
    const first = renderForecast()
    expect(screen.getByRole('img', { name: 'Occupied room nights forecast' })).toHaveAttribute(
      'viewBox',
      '0 0 312 240',
    )
    first.unmount()

    width = 150
    renderForecast()
    expect(screen.getByRole('img', { name: 'Occupied room nights forecast' })).toHaveAttribute(
      'viewBox',
      '0 0 280 240',
    )
  })
})
