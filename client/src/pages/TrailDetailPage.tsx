import { useEffect, useRef, useState } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom'
import { deleteTrail, getTrail } from '../api/trails'
import { TrailImage, TrailPlaceholder } from '../components/TrailImage'
import TrailWeather from '../components/TrailWeather'
import TrailRating from '../components/TrailRating'
import TrailComments from '../components/TrailComments'
import TrailFavorite from '../components/TrailFavorite'
import { useAuth } from '../hooks/useAuth'
import { tokenRevision } from '../services/token'
import type { ApiError } from '../types/auth'
import {
  difficultyLabels, flagLabels, seasonLabels, timeOfDayLabels, trailFlags, trailTypeLabels,
  type Trail,
} from '../types/trail'
import { duration, notice, trailId } from '../utils/trail'
import './trails.css'

const dates = new Intl.DateTimeFormat('sr-Latn', {
  dateStyle: 'medium',
  timeStyle: 'short',
})

export default function TrailDetailPage() {
  const { user } = useAuth()
  const { id } = useParams()
  const revision = tokenRevision()

  return user && (
    <Detail
      key={revision + ':' + id}
      revision={revision}
      userId={user.id}
      id={trailId(id)}
      canInteract={
        user.role === 'HIKER' ||
        user.role === 'AUTHOR'
      }
    />
  )
}

function Detail({
  revision,
  userId,
  id,
  canInteract,
}: {
  revision: number
  userId: number
  id: number | null
  canInteract: boolean
}) {
  const navigate = useNavigate()
  const message = notice(useLocation().state)

  const [trail, setTrail] = useState<Trail>()
  const [loadError, setLoadError] =
    useState(id === null ? 'Staza nije pronađena.' : '')

  const [retry, setRetry] = useState(0)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const lock = useRef(false)

  useEffect(() => {
    if (id === null) return

    let active = true

    const current = () =>
      active && revision === tokenRevision()

    getTrail(id).then(result => {
      if (current()) setTrail(result)
    }).catch((reason: ApiError) => {
      if (current()) {
        setLoadError(
          reason.message || 'Učitavanje nije uspjelo.'
        )
      }
    })

    return () => {
      active = false
    }
  }, [id, revision, retry])

  async function remove() {
    if (
      !trail ||
      lock.current ||
      revision !== tokenRevision()
    ) return

    if (!window.confirm(
      'Trajno obrisati stazu „' + trail.name + '“?'
    )) return

    lock.current = true
    setBusy(true)
    setError('')

    try {
      await deleteTrail(trail.id)

      if (revision !== tokenRevision()) return

      navigate('/trails', {
        replace: true,
        state: {
          notice: 'Staza je obrisana.',
        },
      })
    } catch (reason) {
      if (revision !== tokenRevision()) return

      setError(
        (reason as ApiError).message ||
        'Brisanje nije uspjelo.'
      )
    } finally {
      lock.current = false

      if (revision === tokenRevision()) {
        setBusy(false)
      }
    }
  }

  const owner = trail?.author.id === userId

  const facts: [string, string][] = trail ? [
    ['Tip staze', trailTypeLabels[trail.trail_type]],
    ['Težina', difficultyLabels[trail.difficulty]],
    ['Dužina', trail.length_km + ' km'],
    ['Ukupan uspon', trail.elevation_gain_m + ' m'],
    [
      'Najviša tačka',
      `${trail.highest_point_m} m (${trail.highest_point_lat}, ${trail.highest_point_lng})`,
    ],
    [
      'Procijenjeno trajanje',
      duration(trail.estimated_duration_minutes),
    ],
    [
      'Preporučena sezona',
      seasonLabels[trail.recommended_season],
    ],
    [
      'Preporučeno doba dana',
      timeOfDayLabels[trail.recommended_time_of_day],
    ],
    [
      'Najveća grupa',
      trail.max_group_size + ' osoba',
    ],
    [
      'Autor',
      trail.author.first_name + ' ' + trail.author.last_name,
    ],
    [
      'Objavljeno',
      dates.format(new Date(trail.created_at)),
    ],
    [
      'Izmijenjeno',
      dates.format(new Date(trail.updated_at)),
    ],
  ] : []

  return (
    <main className="trails-page">
      <header className="trails-hero">
        <div className="trails-hero-inner">
          <div>
            <Link
              className="trails-back"
              to="/trails"
            >
              ← Sve staze
            </Link>

            <h1>
              {trail?.name ?? 'Planinarska staza'}
            </h1>

            {trail && <p>{trail.mountain_range}</p>}
          </div>

          {owner && trail && (
            <div className="trails-actions">
              <Link
                className="trails-btn trails-btn-accent"
                to={`/trails/${trail.id}/edit`}
              >
                Izmijeni
              </Link>

              <button
                className="trails-btn trails-btn-danger"
                disabled={busy}
                onClick={remove}
              >
                {busy ? 'Brisanje…' : 'Obriši'}
              </button>
            </div>
          )}
        </div>
      </header>

      <section className="trails-content">
        {message && (
          <p className="trails-notice" role="status">
            {message}
          </p>
        )}

        {error && (
          <p className="trails-error" role="alert">
            {error}
          </p>
        )}

        {!trail ? (
          loadError ? (
            <div>
              <p className="trails-error" role="alert">
                {loadError}
              </p>

              {id !== null && (
                <button
                  className="trails-btn trails-btn-outline"
                  onClick={() => {
                    setLoadError('')
                    setRetry(n => n + 1)
                  }}
                >
                  Pokušaj ponovo
                </button>
              )}
            </div>
          ) : (
            <p role="status">
              Učitavanje staze…
            </p>
          )
        ) : (
          <>
            <div className="trails-detail">
              <div>
                <dl className="trails-facts">
                  {facts.map(([term, value]) => (
                    <div key={term}>
                      <dt>{term}</dt>
                      <dd>{value}</dd>
                    </div>
                  ))}
                </dl>

                <h2>Opis rute</h2>

                <p className="trails-prose">
                  {trail.route_description}
                </p>

                <h2>Oprema</h2>

                <p className="trails-prose">
                  {trail.equipment}
                </p>
              </div>

              <aside>
                <div className="trails-detail-media">
                  {trail.image ? (
                    <TrailImage
                      key={trail.updated_at}
                      id={trail.id}
                      revision={revision}
                      name={trail.name}
                    />
                  ) : (
                    <TrailPlaceholder />
                  )}
                </div>

                <ul className="trails-badges">
                  {trailFlags
                    .filter(flag => trail[flag])
                    .map(flag => (
                      <li
                        className="trails-badge trails-badge-accent"
                        key={flag}
                      >
                        {flagLabels[flag]}
                      </li>
                    ))}
                </ul>

                {canInteract && !owner && (
                  <TrailFavorite
                    trailId={trail.id}
                    revision={revision}
                  />
                )}

                {canInteract && (
                  <TrailRating
                    trailId={trail.id}
                    owner={owner}
                    revision={revision}
                  />
                )}
              </aside>
            </div>

            <TrailWeather trailId={trail.id} />

            {canInteract && (
              <TrailComments
                trailId={trail.id}
                userId={userId}
                owner={owner}
                revision={revision}
              />
            )}
          </>
        )}
      </section>
    </main>
  )
}