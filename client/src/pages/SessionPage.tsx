import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../hooks/useAuth'

export default function SessionPage({ title }: { title?: string }) {
  const auth = useAuth()
  const [pending, setPending] = useState(false)
  const [uncertain, setUncertain] = useState(false)

  async function logout() {
    if (pending) return
    setPending(true)
    try {
      await auth.logout()
    } catch {
      setUncertain(true)
    } finally {
      setPending(false)
    }
  }

  return <main className="auth">
    <aside><strong>△ Planinarske staze</strong></aside>
    <section>
      <h1>{title ?? 'Dobro došli'}</h1>
      {auth.user ? <>
        <p>{auth.user.first_name} {auth.user.last_name} · {auth.user.role}</p>

        {auth.user.role === 'ADMIN' && <Link to="/admin">Administratorski panel</Link>}

        <p><Link to="/trails">Planinarske staze</Link></p>

        {['HIKER', 'AUTHOR'].includes(auth.user.role) &&
          <p><Link to="/favorites">Omiljene staze</Link></p>}

        {auth.user.role === 'AUTHOR' && <p><Link to="/trails/new">Nova staza</Link></p>}

        {['HIKER', 'AUTHOR'].includes(auth.user.role) && <nav>
          <Link to="/profile">Moj profil</Link>
          <p><Link to="/role-requests">Zahtjevi za ulogu autora</Link></p>
        </nav>}

        {uncertain && <p role="alert">Serverski opoziv nije potvrđen. Lokalno brisanje ne opoziva druge kopije tokena.</p>}

        <button className="primary" disabled={pending} onClick={logout}>
          {pending ? 'Odjava…' : uncertain ? 'Ponovi odjavu' : 'Odjavi se'}
        </button>

        {uncertain && <button disabled={pending} onClick={auth.clearSession}>Obriši samo lokalnu sesiju</button>}
      </> : <Link to="/login">Prijavite se</Link>}

      {title && <p><Link to="/">Početna</Link></p>}

      <Link className="health-link" to="/health">Status sistema</Link>
    </section>
  </main>
}