import { afterEach, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import api from '../api/client'
import TrailWeather from './TrailWeather'

const weather = {
  stale: false, timezone: 'Europe/Sarajevo',
  current: {
    time: '2026-01-31T23:45:00', temperature_c: -2, wind_kmh: 15,
    precipitation_mm: 0, visibility_m: 750,
  },
  days: [1, 2, 3].map(n => ({
    day: '2026-02-0' + n, low_c: -1, high_c: n, max_wind_kmh: 20, precipitation_mm: n,
  })),
}

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

it('loads conditions and three days using trail local time', async () => {
  const get = vi.spyOn(api, 'get').mockResolvedValue({ status: 200, data: { weather } })
  render(<TrailWeather trailId={7} />)
  expect(screen.getByRole('status')).toBeTruthy()
  expect(await screen.findByText('-2 °C')).toBeTruthy()
  expect(get).toHaveBeenCalledWith('/trails/7/weather', { signal: expect.any(AbortSignal) })
  for (const text of ['15 km/h', '0 mm', '750 m', '31.01.2026. 23:45', '03.02.2026.', '-1 do 3 °C']) {
    expect(screen.getByText(text)).toBeTruthy()
  }
  expect(screen.getAllByRole('article')).toHaveLength(3)
  expect(screen.queryByRole('alert')).toBeNull()
})

it('retries an unavailable forecast and marks the backup', async () => {
  vi.spyOn(api, 'get').mockRejectedValueOnce({ status: 503 })
    .mockResolvedValueOnce({ status: 200, data: { weather: { ...weather, stale: true } } })
  render(<TrailWeather trailId={2} />)
  expect(await screen.findByText(/trenutno nije dostupna/)).toBeTruthy()
  fireEvent.click(screen.getByRole('button'))
  expect(await screen.findByText(/Zastareli podaci/)).toBeTruthy()
  expect(screen.getByText('31.01.2026. 23:45')).toBeTruthy()
})

it('isolates malformed data and cancels requests on trail changes', async () => {
  const get = vi.spyOn(api, 'get').mockImplementationOnce(() => new Promise(() => {}))
    .mockResolvedValueOnce({ status: 200, data: { weather: { ...weather, days: [] } } })
  const view = render(<TrailWeather trailId={1} />)
  view.rerender(<TrailWeather trailId={2} />)
  expect(get.mock.calls[0][1]?.signal?.aborted).toBe(true)
  expect(await screen.findByText(/Učitavanje prognoze nije uspelo/)).toBeTruthy()
})
