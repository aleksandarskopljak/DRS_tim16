import { useEffect, useEffectEvent, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { getRoleRequests, submitRoleRequest } from '../api/roleRequests'
import { useAuth } from '../hooks/useAuth'
import { tokenRevision } from '../services/token'
import type { ApiError } from '../types/auth'
import type { RoleRequest } from '../types/roleRequest'
import './auth.css'

const dates = new Intl.DateTimeFormat('sr-Latn', { dateStyle: 'medium', timeStyle: 'short' })
const labels = { PENDING: 'Na čekanju', APPROVED: 'Odobren', REJECTED: 'Odbijen' }

export default function RoleRequestsPage() {
  const { user } = useAuth()
  const revision = tokenRevision()
  return user && <Requests key={revision} revision={revision} id={user.id} />
}

function Requests({ id, revision }: { id: number; revision: number }) {
  const { user, verifyAuthor } = useAuth()
  const [history, setHistory] = useState<RoleRequest[]>([])
  const [phase, setPhase] = useState<'loading' | 'ready' | 'sending' | 'failed'>('loading')
  const [attempt, setAttempt] = useState(0)
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')
  const sending = useRef(false)
  const hiker = user?.role === 'HIKER'
  const pending = history.some(item => item.status === 'PENDING')
  const approved = history.some(item => item.status === 'APPROVED')
  const busy = phase === 'loading' || phase === 'sending'

  const confirmApproval = useEffectEvent(async () => {
    if (hiker) await verifyAuthor()
  })

  useEffect(() => {
    let active = true
    const current = () => active && revision === tokenRevision()
    async function load() {
      try {
        const items = await getRoleRequests(id)
        if (!current()) return
        setHistory(items)
        if (items.some(item => item.status === 'APPROVED')) await confirmApproval()
        if (current()) setPhase('ready')
      } catch (reason) {
        if (!current()) return
        setError((reason as ApiError).message || 'Učitavanje nije uspjelo.')
        setPhase('failed')
      }
    }
    void load()
    return () => { active = false }
  }, [attempt, id, revision])

  function refresh(message = '') {
    setNotice(message)
    setError('')
    setPhase('loading')
    setAttempt(n => n + 1)
  }

  async function submit() {
    if (!hiker || pending || approved || phase !== 'ready' || sending.current || revision !== tokenRevision()) return
    sending.current = true
    setPhase('sending')
    setNotice('')
    try {
      const result = await submitRoleRequest(id)
      if (revision !== tokenRevision()) return
      setHistory(items => [result.role_request, ...items])
      setNotice(result.message)
      setPhase('ready')
    } catch (reason) {
      if (revision !== tokenRevision()) return
      const failure = reason as ApiError
      if (failure.status === 409) refresh('Zahtjev je već na čekanju.')
      else if (failure.status === 403) refresh(failure.message)
      else {
        setError(failure.message || 'Slanje nije uspjelo.')
        setPhase('failed')
      }
    } finally {
      sending.current = false
    }
  }

  return <main className="auth">
    <aside><strong>△ Planinarske staze</strong></aside>
    <section className="signup">
      <Link to="/">← Početna</Link>
      <h1>Uloga autora</h1>
      {!hiker && <p>Već imate ulogu autora.</p>}
      {notice && <p role="status">{notice}</p>}
      {error && <p role="alert">{error}</p>}
      {busy && <p role="status">{phase === 'sending' ? 'Slanje zahtjeva…' : 'Učitavanje statusa…'}</p>}
      {hiker && !approved && !pending && phase !== 'loading' &&
        <button className="primary" disabled={phase !== 'ready'} onClick={submit}>
          {history.length ? 'Podnesi novi zahtjev' : 'Podnesi zahtjev'}
        </button>}
      <button disabled={busy} onClick={() => refresh()}>Osvježi status</button>
      <h2>Istorija zahtjeva</h2>
      {!history.length && phase === 'ready' && <p>Još nemate zahtjeva.</p>}
      {history.map(item => <article key={item.id}>
        <h3>{labels[item.status]} ({item.status})</h3>
        <p>Podnesen <time dateTime={item.created_at}>{dates.format(new Date(item.created_at))}</time></p>
        {item.reviewed_at && <p>Pregledan <time dateTime={item.reviewed_at}>
          {dates.format(new Date(item.reviewed_at))}
        </time></p>}
        {item.rejection_reason && <p>Razlog odbijanja — {item.rejection_reason}</p>}
      </article>)}
    </section>
  </main>
}
