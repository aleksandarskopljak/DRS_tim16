import { useEffect, useRef, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'

import {
  listMyTrails,
  listTrails,
  listFavoriteTrails,
} from '../api/trails'

import { removeFavorite } from '../api/favorites'
import { TrailImage, TrailPlaceholder } from '../components/TrailImage'
import { useAuth } from '../hooks/useAuth'
import { tokenRevision } from '../services/token'

import type { ApiError, AuthUser } from '../types/auth'
import {
  difficultyLabels,
  trailTypeLabels,
  type TrailSummary,
} from '../types/trail'

import { duration, notice } from '../utils/trail'

import './trails.css'


interface TrailsPageProps {
  favorites?: boolean
}


export default function TrailsPage({
  favorites = false,
}: TrailsPageProps) {
  const { user } = useAuth()
  const revision = tokenRevision()

  return user && (
    <Trails
      key={`${revision}:${favorites}`}
      revision={revision}
      user={user}
      favorites={favorites}
    />
  )
}


function Trails({
  revision,
  user,
  favorites,
}: {
  revision: number
  user: AuthUser
  favorites: boolean
}) {
  const author = user.role === 'AUTHOR'

  const canUseFavorites =
    user.role === 'HIKER' ||
    user.role === 'AUTHOR'

  const message = notice(useLocation().state)

  const [mine, setMine] = useState(false)
  const [retry, setRetry] = useState(0)

  const [result, setResult] = useState<{
    key: string
    items: TrailSummary[]
    error?: string
  }>()

  const [busyId, setBusyId] =
    useState<number | null>(null)

  const [actionError, setActionError] = useState('')
  const [success, setSuccess] = useState('')

  const lock = useRef(false)
  const mounted = useRef(false)

  const key = `${favorites}:${mine}:${retry}`
  const loading = result?.key !== key
  const items = loading ? [] : result.items

  useEffect(() => {
    mounted.current = true

    return () => {
      mounted.current = false
    }
  }, [])

  useEffect(() => {
    let active = true

    const current = () =>
      active && revision === tokenRevision()

    const request = favorites
      ? listFavoriteTrails()
      : mine
        ? listMyTrails(user.id)
        : listTrails()

    request.then(items => {
      if (current()) {
        setResult({ key, items })
      }
    }).catch((reason: ApiError) => {
      if (current()) {
        setResult({
          key,
          items: [],
          error:
            reason.message ||
            'Učitavanje nije uspjelo.',
        })
      }
    })

    return () => {
      active = false
    }
  }, [key, mine, favorites, revision, user.id])


  function currentSession() {
    return (
      mounted.current &&
      revision === tokenRevision()
    )
  }


  async function removeFromFavorites(
    trail: TrailSummary
  ) {
    if (
      !favorites ||
      lock.current ||
      !currentSession()
    ) {
      return
    }

    lock.current = true

    setBusyId(trail.id)
    setActionError('')
    setSuccess('')

    try {
      await removeFavorite(trail.id)

      if (!currentSession()) {
        return
      }

      setResult(previous => {
        if (!previous || previous.key !== key) {
          return previous
        }

        return {
          ...previous,
          items: previous.items.filter(
            item => item.id !== trail.id
          ),
        }
      })

      setSuccess(
        `Staza „${trail.name}“ je uklonjena iz omiljenih.`
      )
    } catch (reason) {
      if (currentSession()) {
        setActionError(
          (reason as ApiError)?.message ||
          'Uklanjanje staze nije uspjelo.'
        )
      }
    } finally {
      lock.current = false

      if (currentSession()) {
        setBusyId(null)
      }
    }
  }


  function refresh() {
    if (lock.current) {
      return
    }

    setActionError('')
    setSuccess('')
    setRetry(previous => previous + 1)
  }


  return (
    <main className="trails-page">
      <header className="trails-hero">
        <div className="trails-hero-inner">
          <div>
            <Link
              className="trails-back"
              to={favorites ? '/trails' : '/'}
            >
              {favorites
                ? '← Sve staze'
                : '← Početna'}
            </Link>

            <h1>
              {favorites
                ? 'Omiljene staze'
                : 'Planinarske staze'}
            </h1>

            <p>
              {favorites
                ? 'Pregledajte planinarske staze koje ste sačuvali.'
                : 'Pronađite rutu po svojoj mjeri: dužina, uspon i težina na jednom mjestu.'}
            </p>
          </div>

          <div className="trails-actions">
            {!favorites && canUseFavorites && (
              <Link
                className="trails-btn trails-btn-accent"
                to="/favorites"
              >
                ♥ Omiljene staze
              </Link>
            )}

            {!favorites && author && (
              <Link
                className="trails-btn trails-btn-primary"
                to="/trails/new"
              >
                Nova staza
              </Link>
            )}
          </div>
        </div>
      </header>

      <section className="trails-content">
        <div className="trails-toolbar">
          {!favorites && author && (
            <div className="trails-segmented">
              <button
                aria-pressed={!mine}
                onClick={() => setMine(false)}
              >
                Sve staze
              </button>

              <button
                aria-pressed={mine}
                onClick={() => setMine(true)}
              >
                Moje staze
              </button>
            </div>
          )}

          {favorites && !loading && !result.error && (
            <p className="trails-muted">
              Broj omiljenih staza: {items.length}
            </p>
          )}

          <button
            className="trails-btn trails-btn-outline"
            disabled={loading || busyId !== null}
            onClick={refresh}
          >
            Osvježi
          </button>
        </div>

        {message && (
          <p className="trails-notice" role="status">
            {message}
          </p>
        )}

        {success && (
          <p className="trails-notice" role="status">
            {success}
          </p>
        )}

        {actionError && (
          <p className="trails-error" role="alert">
            {actionError}
          </p>
        )}

        {loading ? (
          <p role="status">
            {favorites
              ? 'Učitavanje omiljenih staza…'
              : 'Učitavanje staza…'}
          </p>
        ) : result.error ? (
          <p className="trails-error" role="alert">
            {result.error}
          </p>
        ) : !items.length && (
          <div className="trails-empty">
            {favorites ? (
              <>
                <p>Još nemate omiljenih staza.</p>

                <Link
                  className="trails-btn trails-btn-primary"
                  to="/trails"
                >
                  Pregledaj staze
                </Link>
              </>
            ) : (
              mine
                ? 'Još niste dodali nijednu stazu.'
                : 'Još nema staza.'
            )}
          </div>
        )}

        <div className="trails-grid">
          {items.map(trail => (
            <article
              className="trails-card"
              key={trail.id}
            >
              <div className="trails-card-media">
                {trail.image ? (
                  <TrailImage
                    id={trail.id}
                    revision={revision}
                    name={trail.name}
                  />
                ) : (
                  <TrailPlaceholder />
                )}
              </div>

              <div className="trails-card-body">
                <div className="trails-badges">
                  <span
                    className={
                      'trails-badge trails-badge-' +
                      trail.difficulty.toLowerCase()
                    }
                  >
                    {difficultyLabels[trail.difficulty]}
                  </span>

                  <span className="trails-badge">
                    {trailTypeLabels[trail.trail_type]}
                  </span>
                </div>

                <h2>
                  <Link to={'/trails/' + trail.id}>
                    {trail.name}
                  </Link>
                </h2>

                <p className="trails-muted">
                  {trail.mountain_range}
                </p>

                <p className="trails-stats">
                  <span>{trail.length_km} km</span>
                  <span>↗ {trail.elevation_gain_m} m</span>

                  <span>
                    {duration(
                      trail.estimated_duration_minutes
                    )}
                  </span>
                </p>

                <p className="trails-muted trails-small">
                  Autor: {trail.author.first_name}{' '}
                  {trail.author.last_name}
                </p>

                {favorites && (
                  <button
                    type="button"
                    className="trails-btn trails-btn-danger"
                    disabled={busyId !== null}
                    onClick={() =>
                      removeFromFavorites(trail)
                    }
                  >
                    {busyId === trail.id
                      ? 'Uklanjanje…'
                      : '♥ Ukloni iz omiljenih'}
                  </button>
                )}
              </div>
            </article>
          ))}
        </div>
      </section>
    </main>
  )
}