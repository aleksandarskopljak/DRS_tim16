import { useEffect, useId, useRef, useState } from 'react'
import type { FormEvent } from 'react'

import {
  getTrailRatings,
  createRating,
  updateRating,
} from '../api/ratings'

import { tokenRevision } from '../services/token'

import type { ApiError } from '../types/auth'
import type {
  RatingSummary,
  RatingValue,
} from '../types/rating'

import '../pages/trail-interactions.css'
import '../pages/trail-rating.css'


interface TrailRatingProps {
  trailId: number
  owner: boolean
  revision: number
}


const VALUES: RatingValue[] = [1, 2, 3, 4, 5]

const numbers = new Intl.NumberFormat('sr-Latn', {
  maximumFractionDigits: 2,
})


function errorMessage(reason: unknown) {
  const error = reason as ApiError | undefined

  return error?.fields?.rating ||
    error?.message ||
    'Čuvanje ocjene nije uspjelo.'
}


export default function TrailRating({
  trailId,
  owner,
  revision,
}: TrailRatingProps) {
  const headingId = useId()

  const [summary, setSummary] =
    useState<RatingSummary | null>(null)

  const [selected, setSelected] =
    useState<RatingValue | null>(null)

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

    getTrailRatings(trailId)
      .then(result => {
        if (current()) {
          setSummary(result)
          setSelected(result.my_rating)
        }
      })
      .catch(reason => {
        if (current()) {
          setLoadError(
            (reason as ApiError)?.message ||
            'Učitavanje ocjena nije uspjelo.'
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


  async function submitRating(event: FormEvent) {
    event.preventDefault()

    if (
      owner ||
      summary === null ||
      selected === null ||
      selected === summary.my_rating ||
      lock.current ||
      !currentSession()
    ) {
      return
    }

    lock.current = true
    setBusy(true)
    setError('')
    setSuccess('')

    const updating = summary.my_rating !== null

    try {
      const result = updating
        ? await updateRating(
            trailId,
            { rating: selected }
          )
        : await createRating(
            trailId,
            { rating: selected }
          )

      if (!currentSession()) {
        return
      }

      setSummary(result)
      setSelected(result.my_rating)

      setSuccess(
        updating
          ? 'Ocjena je uspješno izmijenjena.'
          : 'Ocjena je uspješno sačuvana.'
      )
    } catch (reason) {
      if (currentSession()) {
        setError(errorMessage(reason))
      }
    } finally {
      lock.current = false

      if (currentSession()) {
        setBusy(false)
      }
    }
  }


  function reloadRatings() {
    if (lock.current || !currentSession()) {
      return
    }

    setSummary(null)
    setSelected(null)
    setLoadError('')
    setError('')
    setSuccess('')
    setRetry(previous => previous + 1)
  }


  return (
    <section
      className="trail-interaction-panel"
      aria-labelledby={headingId}
    >
      <div className="trail-interaction-heading">
        <h2 id={headingId}>
          Ocjene staze
        </h2>
      </div>

      {loadError ? (
        <div>
          <p className="trails-error" role="alert">
            {loadError}
          </p>

          <button
            type="button"
            className="trails-btn trails-btn-outline"
            onClick={reloadRatings}
          >
            Pokušaj ponovo
          </button>
        </div>
      ) : summary === null ? (
        <p role="status">
          Učitavanje ocjena…
        </p>
      ) : (
        <>
          <div className="trail-rating-summary">
            <div className="trail-rating-average">
              <span
                className="trail-rating-average-star"
                aria-hidden="true"
              >
                ★
              </span>

              <strong>
                {summary.average_rating === null
                  ? '—'
                  : numbers.format(
                      summary.average_rating
                    )}
              </strong>

              <span>/ 5</span>
            </div>

            <div>
              <strong>Prosječna ocjena</strong>

              <p className="trails-muted">
                Broj ocjena: {summary.rating_count}
              </p>
            </div>
          </div>

          {summary.rating_count === 0 && (
            <p className="trails-muted">
              Staza još uvijek nema ocjena.
            </p>
          )}

          {error && (
            <div>
              <p className="trails-error" role="alert">
                {error}
              </p>

              <button
                type="button"
                className="trails-btn trails-btn-outline"
                disabled={busy}
                onClick={reloadRatings}
              >
                Osvježi ocjene
              </button>
            </div>
          )}

          {success && (
            <p className="trails-notice" role="status">
              {success}
            </p>
          )}

          {owner ? (
            <p className="trail-rating-owner trails-muted">
              Ne možete ocijeniti sopstvenu stazu.
            </p>
          ) : (
            <form
              className="trail-rating-form"
              onSubmit={submitRating}
            >
              <fieldset
                className="trail-rating-fieldset"
                disabled={busy}
              >
                <legend>
                  {summary.my_rating === null
                    ? 'Ocijenite stazu'
                    : 'Izmijenite svoju ocjenu'}
                </legend>

                <div className="trail-rating-stars">
                  {VALUES.map(value => (
                    <button
                      key={value}
                      type="button"
                      className={
                        'trail-rating-star' +
                        (
                          selected !== null &&
                          value <= selected
                            ? ' selected'
                            : ''
                        )
                      }
                      aria-label={
                        `Ocjena ${value} od 5`
                      }
                      aria-pressed={
                        selected === value
                      }
                      onClick={() => {
                        setSelected(value)
                        setError('')
                        setSuccess('')
                      }}
                    >
                      <span aria-hidden="true">
                        {selected !== null &&
                        value <= selected
                          ? '★'
                          : '☆'}
                      </span>
                    </button>
                  ))}
                </div>
              </fieldset>

              <p className="trails-muted">
                {selected === null
                  ? 'Izaberite ocjenu od 1 do 5.'
                  : `Izabrana ocjena: ${selected}/5`}
              </p>

              {summary.my_rating !== null && (
                <p className="trails-muted">
                  Vaša sačuvana ocjena:{' '}
                  {summary.my_rating}/5
                </p>
              )}

              <div className="trail-rating-actions">
                <button
                  type="submit"
                  className="trails-btn trails-btn-primary"
                  disabled={
                    busy ||
                    selected === null ||
                    selected === summary.my_rating
                  }
                >
                  {busy
                    ? 'Čuvanje…'
                    : summary.my_rating === null
                      ? 'Sačuvaj ocjenu'
                      : 'Izmijeni ocjenu'}
                </button>
              </div>
            </form>
          )}
        </>
      )}
    </section>
  )
}