import { useCallback, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { deleteUser, listRequests, listUsers, review } from '../api/admin'
import { connectAdmin, type Connection } from '../services/adminSocket'
import { tokenRevision } from '../services/token'
import type { AdminRequest, Filter } from '../types/admin'
import type { ApiError } from '../types/auth'
import './admin.css'

const dates = new Intl.DateTimeFormat('sr-Latn', { dateStyle: 'medium', timeStyle: 'short' })
const format = (date: string) => dates.format(new Date(date))

function message(reason: unknown) {
  const error = reason as ApiError
  return error.fields?.rejection_reason || error.message || 'Zahtjev nije uspio.'
}

function useList<T>(load: () => Promise<T[]>, revision: number) {
  const [version, setVersion] = useState(0)
  const reload = useCallback(() => setVersion(n => n + 1), [])
  const [result, setResult] = useState<{
    load: typeof load; version: number; items: T[]; error?: string
  }>()
  useEffect(() => {
    let active = true
    const current = () => active && revision === tokenRevision()
    load().then(items => {
      if (current()) setResult({ load, version, items })
    }).catch(reason => {
      if (current()) setResult({ load, version, items: [], error: message(reason) })
    })
    return () => { active = false }
  }, [load, revision, version])
  const same = result?.load === load
  const loading = !same || result.version !== version
  return { reload, loading, items: same ? result.items : [], error: !loading && result.error }
}

export default function AdminPage() {
  const revision = tokenRevision()
  return <Panel key={revision} revision={revision} />
}

function Panel({ revision }: { revision: number }) {
  const [filter, setFilter] = useState<Filter>('')
  const fetchRequests = useCallback(() => listRequests(filter), [filter])
  const users = useList(listUsers, revision)
  const requests = useList(fetchRequests, revision)
  const { reload: reloadUsers } = users
  const { reload: reloadRequests } = requests
  const refresh = useCallback(() => {
    reloadUsers()
    reloadRequests()
  }, [reloadUsers, reloadRequests])
  const [connection, setConnection] = useState<Connection>('Povezivanje')
  const [retry, setRetry] = useState(0)
  const [busy, setBusy] = useState(false)
  const lock = useRef(false)
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    try {
      return connectAdmin(revision, setConnection, refresh, reloadRequests)
    } catch {
      const timer = setTimeout(() => setConnection('Prekinuto'), 0)
      return () => clearTimeout(timer)
    }
  }, [revision, retry, refresh, reloadRequests])

  async function perform(action: () => Promise<void>, success: string) {
    if (lock.current || revision !== tokenRevision()) return
    lock.current = true
    setBusy(true)
    setNotice('')
    setError('')
    try {
      await action()
      if (revision !== tokenRevision()) return
      setNotice(success)
      refresh()
    } catch (reason) {
      if (revision !== tokenRevision()) return
      setError(message(reason))
      const { status } = reason as ApiError
      if (status === 409 || status === 404 || status === null) refresh()
    } finally {
      lock.current = false
      if (revision === tokenRevision()) setBusy(false)
    }
  }

  return <main className="admin">
    <header>
      <Link to="/">← Početna</Link>
      <h1>Administratorski panel</h1>
      <div className="actions">
        <span role="status">WebSocket · {connection}</span>
        {connection === 'Prekinuto' && <button onClick={() => {
          setConnection('Povezivanje')
          setRetry(n => n + 1)
        }}>Poveži ponovo</button>}
        <button onClick={refresh} disabled={busy}>Osvježi podatke</button>
      </div>
    </header>
    <div className="feedback" aria-live="polite">
      {busy && <p>Obrada…</p>}
      {notice && <p role="status">{notice}</p>}
      {error && <p role="alert">{error}</p>}
    </div>
    <div className="columns">
      <section>
        <h2>Zahtjevi za ulogu autora</h2>
        <label>Status zahtjeva <select value={filter} onChange={e => setFilter(e.target.value as Filter)}>
          <option value="">Svi</option>
          {['PENDING', 'APPROVED', 'REJECTED'].map(s => <option key={s}>{s}</option>)}
        </select></label>
        {requests.loading ? <p role="status">Učitavanje zahtjeva…</p>
          : requests.error ? <p role="alert">{requests.error}</p>
          : !requests.items.length && <p>Nema zahtjeva.</p>}
        {requests.items.map(item => <Request key={item.id} item={item}
          disabled={busy || requests.loading}
          decide={reason => perform(() => review(item, reason),
            reason === undefined ? 'Zahtjev je odobren.' : 'Zahtjev je odbijen.')} />)}
      </section>
      <section>
        <h2>Korisnici</h2>
        {users.loading ? <p role="status">Učitavanje korisnika…</p>
          : users.error ? <p role="alert">{users.error}</p>
          : !users.items.length && <p>Nema korisnika.</p>}
        {users.items.map(user => <article key={user.id}>
          <h3>{user.first_name} {user.last_name} · {user.role}</h3>
          <p>{user.email}</p>
          <p>Registracija · {format(user.created_at)}</p>
          {user.role !== 'ADMIN' && <button className="danger" disabled={busy || users.loading}
            onClick={() => {
              if (window.confirm('Trajno obrisati nalog ' + user.email + '?'))
                void perform(() => deleteUser(user), 'Korisnički nalog je obrisan.')
            }}>Obriši nalog</button>}
        </article>)}
      </section>
    </div>
  </main>
}

function Request({ item, disabled, decide }: {
  item: AdminRequest; disabled: boolean; decide: (reason?: string) => void
}) {
  const [reason, setReason] = useState<string | null>(null)
  const { user } = item
  return <article>
    <strong>{item.status}</strong>
    <h3>{user.first_name} {user.last_name} · {user.role}</h3>
    <p>{user.email}</p>
    <p>Podnesen · {format(item.created_at)}</p>
    {item.reviewed_at && <p>Obrađen · {format(item.reviewed_at)}</p>}
    {item.rejection_reason && <p>Razlog odbijanja · {item.rejection_reason}</p>}
    {item.status === 'PENDING' && user.role === 'HIKER' && (reason === null ?
      <div className="actions">
        <button disabled={disabled} onClick={() => decide()}>Odobri</button>
        <button disabled={disabled} className="danger" onClick={() => setReason('')}>Odbij</button>
      </div> : <>
        <label>Razlog odbijanja (do 1000 znakova)
          <textarea disabled={disabled} value={reason} onChange={e => setReason(e.target.value)} />
        </label>
        <div className="actions">
          <button className="danger" disabled={disabled} onClick={() => decide(reason)}>Potvrdi odbijanje</button>
          <button disabled={disabled} onClick={() => setReason(null)}>Odustani</button>
        </div>
      </>)}
  </article>
}
