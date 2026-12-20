import { useEffect, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { listMyTrails, listTrails } from '../api/trails'
import { TrailImage, TrailPlaceholder } from '../components/TrailImage'
import { useAuth } from '../hooks/useAuth'
import { tokenRevision } from '../services/token'
import type { ApiError, AuthUser } from '../types/auth'
import { difficultyLabels, trailTypeLabels, type TrailSummary } from '../types/trail'
import { duration, notice } from '../utils/trail'
import './trails.css'

export default function TrailsPage() {
  const { user } = useAuth()
  const revision = tokenRevision()
  return user && <Trails key={revision} revision={revision} user={user} />
}

function Trails({ revision, user }: { revision: number; user: AuthUser }) {
  const author = user.role === 'AUTHOR'
  const message = notice(useLocation().state)
  const [mine, setMine] = useState(false)
  const [retry, setRetry] = useState(0)
  const [result, setResult] = useState<{ key: string; items: TrailSummary[]; error?: string }>()
  const key = mine + ':' + retry
  const loading = result?.key !== key
  const items = loading ? [] : result.items

  useEffect(() => {
    let active = true
    const current = () => active && revision === tokenRevision()
    const request = mine ? listMyTrails(user.id) : listTrails()
    request.then(items => {
      if (current()) setResult({ key, items })
    }).catch((reason: ApiError) => {
      if (current()) setResult({ key, items: [], error: reason.message || 'Učitavanje nije uspjelo.' })
    })
    return () => { active = false }
  }, [key, mine, revision, user.id])

  return <main className="trails-page">
    <header className="trails-hero">
      <div className="trails-hero-inner">
        <div>
          <Link className="trails-back" to="/">← Početna</Link>
          <h1>Planinarske staze</h1>
          <p>Pronađite rutu po svojoj mjeri: dužina, uspon i težina na jednom mjestu.</p>
        </div>
        {author && <Link className="trails-btn trails-btn-primary" to="/trails/new">Nova staza</Link>}
      </div>
    </header>
    <section className="trails-content">
      <div className="trails-toolbar">
        {author && <div className="trails-segmented">
          <button aria-pressed={!mine} onClick={() => setMine(false)}>Sve staze</button>
          <button aria-pressed={mine} onClick={() => setMine(true)}>Moje staze</button>
        </div>}
        <button className="trails-btn trails-btn-outline" disabled={loading}
          onClick={() => setRetry(n => n + 1)}>Osvježi</button>
      </div>
      {message && <p className="trails-notice" role="status">{message}</p>}
      {loading ? <p role="status">Učitavanje staza…</p>
        : result.error ? <p className="trails-error" role="alert">{result.error}</p>
        : !items.length && <p className="trails-empty">{mine ? 'Još niste dodali nijednu stazu.' : 'Još nema staza.'}</p>}
      <div className="trails-grid">
        {items.map(trail => <article className="trails-card" key={trail.id}>
          <div className="trails-card-media">
            {trail.image ? <TrailImage id={trail.id} revision={revision} name={trail.name} /> : <TrailPlaceholder />}
          </div>
          <div className="trails-card-body">
            <div className="trails-badges">
              <span className={'trails-badge trails-badge-' + trail.difficulty.toLowerCase()}>
                {difficultyLabels[trail.difficulty]}
              </span>
              <span className="trails-badge">{trailTypeLabels[trail.trail_type]}</span>
            </div>
            <h2><Link to={'/trails/' + trail.id}>{trail.name}</Link></h2>
            <p className="trails-muted">{trail.mountain_range}</p>
            <p className="trails-stats">
              <span>{trail.length_km} km</span>
              <span>↗ {trail.elevation_gain_m} m</span>
              <span>{duration(trail.estimated_duration_minutes)}</span>
            </p>
            <p className="trails-muted trails-small">Autor: {trail.author.first_name} {trail.author.last_name}</p>
          </div>
        </article>)}
      </div>
    </section>
  </main>
}
