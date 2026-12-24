import { useEffect, useState } from 'react'
import { getTrailWeather } from '../api/trails'

type Weather = Awaited<ReturnType<typeof getTrailWeather>>

function dateLabel(date: string) {
  return date.slice(0, 10).split('-').reverse().join('.') + '.'
}

export default function TrailWeather({ trailId }: { trailId: number }) {
  const [attempt, retry] = useState(0)
  return (
    <section aria-label="Vremenska prognoza">
      <h2>Vremenska prognoza na najvišoj tački</h2>
      <Forecast key={trailId + ':' + attempt} trailId={trailId} onRetry={() => retry(attempt + 1)} />
    </section>
  )
}

function Forecast({ trailId, onRetry }: { trailId: number, onRetry: () => void }) {
  const [result, setResult] = useState<Weather | string | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    const { signal } = controller
    getTrailWeather(trailId, signal).then(weather => {
      if (!signal.aborted) setResult(weather)
    }).catch(error => {
      if (!signal.aborted) setResult(error?.status === 503
        ? 'Prognoza trenutno nije dostupna.'
        : 'Učitavanje prognoze nije uspelo.')
    })
    return () => controller.abort()
  }, [trailId])

  if (!result) return <p role="status">Učitavanje prognoze…</p>
  if (typeof result === 'string') return (
    <>
      <p role="alert" className="trails-error">{result}</p>
      <button type="button" className="trails-btn trails-btn-primary" onClick={onRetry}>
        Ponovi učitavanje prognoze
      </button>
    </>
  )

  return (
    <>
      {result.stale && <p className="trails-error" role="alert">
        Zastareli podaci. Prikazana je poslednja dostupna prognoza.
      </p>}
      <p>Poslednje ažuriranje: <time dateTime={result.time}>
        {dateLabel(result.time)} {result.time.slice(11, 16)}
      </time> ({result.timezone})</p>
      <dl className="trails-facts">
        <div><dt>Temperatura</dt><dd>{result.temperature} °C</dd></div>
        <div><dt>Vetar</dt><dd>{result.wind} km/h</dd></div>
        <div><dt>Padavine</dt><dd>{result.precipitation} mm</dd></div>
        <div><dt>Vidljivost</dt><dd>{result.visibility} m</dd></div>
      </dl>
      <h3>Naredna tri dana</h3>
      <div className="trails-weather-days">
        {result.days.map(day => (
          <article key={day.date}>
            <time dateTime={day.date}>{dateLabel(day.date)}</time>
            <strong>{day.low} do {day.high} °C</strong>
            <span>Maks. vetar {day.wind} km/h</span>
            <span>Padavine {day.precipitation} mm</span>
          </article>
        ))}
      </div>
    </>
  )
}
