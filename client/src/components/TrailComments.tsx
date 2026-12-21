import { useEffect, useId, useRef, useState } from 'react'
import type { FormEvent } from 'react'

import {
  getTrailComments,
  createComment,
  updateComment,
  deleteComment,
} from '../api/comments'

import { tokenRevision } from '../services/token'

import type { ApiError } from '../types/auth'
import type { TrailComment } from '../types/comment'

import '../pages/trail-interactions.css'


interface TrailCommentsProps {
  trailId: number
  userId: number
  owner: boolean
  revision: number
}


const MAX_LENGTH = 2000

const dates = new Intl.DateTimeFormat('sr-Latn', {
  dateStyle: 'medium',
  timeStyle: 'short',
})


function sortComments(comments: TrailComment[]) {
  return [...comments].sort(
    (a, b) =>
      Date.parse(b.created_at) -
      Date.parse(a.created_at) ||
      b.id - a.id
  )
}


function errorMessage(
  reason: unknown,
  fallback: string
) {
  const error = reason as ApiError | undefined

  return error?.fields?.content ||
    error?.message ||
    fallback
}


function validContent(content: string) {
  const trimmed = content.trim()

  return (
    trimmed.length > 0 &&
    Array.from(trimmed).length <= MAX_LENGTH &&
    !trimmed.includes('\0')
  )
}


export default function TrailComments({
  trailId,
  userId,
  owner,
  revision,
}: TrailCommentsProps) {
  const headingId = useId()
  const contentId = useId()
  const editId = useId()

  const [comments, setComments] =
    useState<TrailComment[] | null>(null)

  const [content, setContent] = useState('')
  const [editingId, setEditingId] =
    useState<number | null>(null)

  const [editContent, setEditContent] = useState('')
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

    getTrailComments(trailId)
      .then(result => {
        if (current()) {
          setComments(sortComments(result.comments))
        }
      })
      .catch(reason => {
        if (current()) {
          setLoadError(
            errorMessage(
              reason,
              'Učitavanje komentara nije uspjelo.'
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


  function beginOperation() {
    if (lock.current || !currentSession()) {
      return false
    }

    lock.current = true
    setBusy(true)
    setError('')
    setSuccess('')

    return true
  }


  function finishOperation() {
    lock.current = false

    if (currentSession()) {
      setBusy(false)
    }
  }


  async function submitComment(event: FormEvent) {
    event.preventDefault()

    if (owner || !currentSession()) {
      return
    }

    if (!validContent(content)) {
      setError(
        'Komentar mora sadržavati od 1 do 2000 karaktera.'
      )
      return
    }

    if (!beginOperation()) {
      return
    }

    try {
      const result = await createComment(
        trailId,
        { content: content.trim() }
      )

      if (!currentSession()) {
        return
      }

      setComments(previous =>
        sortComments([
          result.comment,
          ...(previous ?? []),
        ])
      )

      setContent('')
      setSuccess('Komentar je uspješno objavljen.')
    } catch (reason) {
      if (currentSession()) {
        setError(
          errorMessage(
            reason,
            'Objavljivanje komentara nije uspjelo.'
          )
        )
      }
    } finally {
      finishOperation()
    }
  }


  function startEditing(comment: TrailComment) {
    if (
      lock.current ||
      !currentSession() ||
      comment.user_id !== userId
    ) {
      return
    }

    setEditingId(comment.id)
    setEditContent(comment.content)
    setError('')
    setSuccess('')
  }


  function cancelEditing() {
    if (lock.current) {
      return
    }

    setEditingId(null)
    setEditContent('')
    setError('')
  }


  async function submitEdit(event: FormEvent) {
    event.preventDefault()

    if (
      editingId === null ||
      !currentSession()
    ) {
      return
    }

    if (!validContent(editContent)) {
      setError(
        'Komentar mora sadržavati od 1 do 2000 karaktera.'
      )
      return
    }

    if (!beginOperation()) {
      return
    }

    try {
      const result = await updateComment(
        editingId,
        { content: editContent.trim() }
      )

      if (!currentSession()) {
        return
      }

      setComments(previous =>
        (previous ?? []).map(comment =>
          comment.id === result.comment.id
            ? result.comment
            : comment
        )
      )

      setEditingId(null)
      setEditContent('')
      setSuccess('Komentar je uspješno izmijenjen.')
    } catch (reason) {
      if (currentSession()) {
        setError(
          errorMessage(
            reason,
            'Izmjena komentara nije uspjela.'
          )
        )
      }
    } finally {
      finishOperation()
    }
  }


  async function removeComment(
    comment: TrailComment
  ) {
    if (
      lock.current ||
      !currentSession() ||
      comment.user_id !== userId
    ) {
      return
    }

    if (!window.confirm(
      'Da li želite trajno obrisati ovaj komentar?'
    )) {
      return
    }

    if (!beginOperation()) {
      return
    }

    try {
      await deleteComment(comment.id)

      if (!currentSession()) {
        return
      }

      setComments(previous =>
        (previous ?? []).filter(
          item => item.id !== comment.id
        )
      )

      if (editingId === comment.id) {
        setEditingId(null)
        setEditContent('')
      }

      setSuccess('Komentar je uspješno obrisan.')
    } catch (reason) {
      if (currentSession()) {
        setError(
          errorMessage(
            reason,
            'Brisanje komentara nije uspjelo.'
          )
        )
      }
    } finally {
      finishOperation()
    }
  }


  return (
    <section
      className="trail-interaction-panel"
      aria-labelledby={headingId}
    >
      <div className="trail-interaction-heading">
        <h2 id={headingId}>
          Komentari
          {comments !== null &&
            ` (${comments.length})`}
        </h2>
      </div>

      {error && (
        <p className="trails-error" role="alert">
          {error}
        </p>
      )}

      {success && (
        <p className="trails-notice" role="status">
          {success}
        </p>
      )}

      {loadError ? (
        <div>
          <p className="trails-error" role="alert">
            {loadError}
          </p>

          <button
            type="button"
            className="trails-btn trails-btn-outline"
            onClick={() => {
              setLoadError('')
              setRetry(value => value + 1)
            }}
          >
            Pokušaj ponovo
          </button>
        </div>
      ) : comments === null ? (
        <p role="status">
          Učitavanje komentara…
        </p>
      ) : (
        <>
          {!owner ? (
            <form
              className="trail-comment-form"
              onSubmit={submitComment}
            >
              <div className="trails-field">
                <label htmlFor={contentId}>
                  Napišite komentar
                </label>

                <textarea
                  id={contentId}
                  value={content}
                  onChange={event =>
                    setContent(event.target.value)
                  }
                  placeholder="Podijelite svoje iskustvo sa staze..."
                  rows={4}
                  disabled={busy}
                  required
                />
              </div>

              <div className="trail-comment-form-footer">
                <span className="trails-muted trails-small">
                  {Array.from(content).length}/{MAX_LENGTH}
                </span>

                <button
                  type="submit"
                  className="trails-btn trails-btn-primary"
                  disabled={
                    busy || !validContent(content)
                  }
                >
                  Objavi komentar
                </button>
              </div>
            </form>
          ) : (
            <p className="trails-muted">
              Ne možete komentarisati sopstvenu stazu.
            </p>
          )}

          {comments.length === 0 ? (
            <div className="trails-empty">
              Još uvijek nema komentara.
            </div>
          ) : (
            <ul className="trail-comments-list">
              {comments.map(comment => (
                <li
                  key={comment.id}
                  className="trail-comment-card"
                >
                  <div className="trail-comment-header">
                    <div className="trail-comment-author">
                      <span
                        className="trail-comment-avatar"
                        aria-hidden="true"
                      >
                        {comment.author.first_name
                          .slice(0, 1)
                          .toUpperCase()}
                        {comment.author.last_name
                          .slice(0, 1)
                          .toUpperCase()}
                      </span>

                      <div>
                        <strong>
                          {comment.author.first_name}{' '}
                          {comment.author.last_name}
                        </strong>

                        <p className="trails-muted trails-small">
                          {dates.format(
                            new Date(comment.created_at)
                          )}

                          {comment.updated_at !==
                            comment.created_at &&
                            ' · Izmijenjeno'}
                        </p>
                      </div>
                    </div>

                    {comment.user_id === userId &&
                      editingId !== comment.id && (
                        <div className="trail-comment-actions">
                          <button
                            type="button"
                            className="trails-btn trails-btn-outline"
                            disabled={busy}
                            onClick={() =>
                              startEditing(comment)
                            }
                          >
                            Izmijeni
                          </button>

                          <button
                            type="button"
                            className="trails-btn trails-btn-danger"
                            disabled={busy}
                            onClick={() =>
                              removeComment(comment)
                            }
                          >
                            Obriši
                          </button>
                        </div>
                      )}
                  </div>

                  {editingId === comment.id ? (
                    <form
                      className="trail-comment-form"
                      onSubmit={submitEdit}
                    >
                      <div className="trails-field">
                        <label htmlFor={editId}>
                          Izmjena komentara
                        </label>

                        <textarea
                          id={editId}
                          value={editContent}
                          onChange={event =>
                            setEditContent(
                              event.target.value
                            )
                          }
                          rows={4}
                          disabled={busy}
                          required
                        />
                      </div>

                      <div className="trail-comment-form-footer">
                        <span className="trails-muted trails-small">
                          {Array.from(editContent).length}
                          /{MAX_LENGTH}
                        </span>

                        <div className="trail-comment-actions">
                          <button
                            type="button"
                            className="trails-btn trails-btn-outline"
                            disabled={busy}
                            onClick={cancelEditing}
                          >
                            Odustani
                          </button>

                          <button
                            type="submit"
                            className="trails-btn trails-btn-primary"
                            disabled={
                              busy ||
                              !validContent(editContent)
                            }
                          >
                            Sačuvaj izmjene
                          </button>
                        </div>
                      </div>
                    </form>
                  ) : (
                    <p className="trail-comment-content">
                      {comment.content}
                    </p>
                  )}
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </section>
  )
}