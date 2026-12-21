import { useEffect, useRef, useState } from 'react'

import {
  getFavoriteStatus,
  addFavorite,
  removeFavorite,
} from '../api/favorites'

import { tokenRevision } from '../services/token'
import type { ApiError } from '../types/auth'

import '../pages/trail-favorite.css'


interface TrailFavoriteProps {
  trailId: number
  revision: number
}


function errorMessage(
  reason: unknown,
  fallback: string
) {
  const error = reason as ApiError | undefined

  return error?.message || fallback
}


export default function TrailFavorite({
  trailId,
  revision,
}: TrailFavoriteProps) {
  const [favorite, setFavorite] =
    useState<boolean | null>(null)

  const [loadError, setLoadError] = useState('')
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [busy, setBusy] = useState(false)
  const [retry, setRetry] = useState(0)

  const lock = useRef(false)
  const mounted = useRef(false)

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

    getFavoriteStatus(trailId)
      .then(result => {
        if (current()) {
          setFavorite(result.is_favorite)
        }
      })
      .catch(reason => {
        if (current()) {
          setLoadError(
            errorMessage(
              reason,
              'Učitavanje statusa nije uspjelo.'
            )
          )
        }
      })

    return () => {
      active = false
    }
  }, [trailId, revision, retry])


  function currentSession() {
    return (
      mounted.current &&
      revision === tokenRevision()
    )
  }


  async function toggleFavorite() {
    if (
      favorite === null ||
      lock.current ||
      !currentSession()
    ) {
      return
    }

    lock.current = true
    setBusy(true)
    setError('')
    setSuccess('')

    try {
      if (favorite) {
        await removeFavorite(trailId)

        if (!currentSession()) {
          return
        }

        setFavorite(false)

        setSuccess(
          'Staza je uklonjena iz omiljenih.'
        )
      } else {
        const result = await addFavorite(trailId)

        if (!currentSession()) {
          return
        }

        setFavorite(result.is_favorite)

        setSuccess(
          'Staza je dodata u omiljene.'
        )
      }
    } catch (reason) {
      if (currentSession()) {
        setError(
          errorMessage(
            reason,
            'Promjena statusa nije uspjela.'
          )
        )
      }
    } finally {
      lock.current = false

      if (currentSession()) {
        setBusy(false)
      }
    }
  }


  function reloadStatus() {
    if (lock.current || !currentSession()) {
      return
    }

    setFavorite(null)
    setLoadError('')
    setError('')
    setSuccess('')
    setRetry(previous => previous + 1)
  }


  return (
    <div className="trail-favorite">
      {loadError ? (
        <>
          <p className="trails-error" role="alert">
            {loadError}
          </p>

          <button
            type="button"
            className="trails-btn trails-btn-outline"
            onClick={reloadStatus}
          >
            Pokušaj ponovo
          </button>
        </>
      ) : favorite === null ? (
        <p
          className="trails-muted trails-small"
          role="status"
        >
          Učitavanje omiljenih…
        </p>
      ) : (
        <>
          <button
            type="button"
            className={
              'trails-btn trail-favorite-button' +
              (favorite ? ' selected' : '')
            }
            disabled={busy}
            onClick={toggleFavorite}
          >
            <span
              className="trail-favorite-icon"
              aria-hidden="true"
            >
              {favorite ? '♥' : '♡'}
            </span>

            {busy
              ? 'Čuvanje…'
              : favorite
                ? 'Ukloni iz omiljenih'
                : 'Dodaj u omiljene'}
          </button>

          {success && (
            <p
              className="trails-notice"
              role="status"
            >
              {success}
            </p>
          )}

          {error && (
            <div>
              <p
                className="trails-error"
                role="alert"
              >
                {error}
              </p>

              <button
                type="button"
                className="trails-btn trails-btn-outline"
                disabled={busy}
                onClick={reloadStatus}
              >
                Osvježi status
              </button>
            </div>
          )}
        </>
      )}
    </div>
  )
}