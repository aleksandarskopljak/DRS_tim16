import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../hooks/useAuth'
import { validate, type Errors, type Fields } from '../utils/validate'
import { returnPath } from '../utils/returnPath'
import { tokenRevision } from '../services/token'
import type { ApiError } from '../types/auth'
import './auth.css'

function Password({ name, register }: { name: string; register: boolean }) {
  const [visible, show] = useState(false)
  const label = visible ? 'Sakrij lozinku' : 'Prikaži lozinku'
  return <div className="secret">
    <input id={name} name={name} required type={visible ? 'text' : 'password'}
      autoComplete={register ? 'new-password' : 'current-password'} aria-describedby={name + '-error'} />
    <button type="button" aria-label={label} title={label} onClick={() => show(!visible)}>
      <svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" aria-hidden>
        <path d="M2 12Q12 -3 22 12Q12 27 2 12Z"/><circle cx="12" cy="12" r="3"/>
        {visible && <path d="M3 3L21 21"/>}
      </svg>
    </button>
  </div>
}

export default function AuthPage({ register = false }: { register?: boolean }) {
  const auth = useAuth()
  const navigate = useNavigate()
  const { state } = useLocation()
  const from = returnPath(state?.from)
  const [errors, setErrors] = useState<Errors>({})
  const [message, notify] = useState('')
  const [busy, setBusy] = useState(false)
  const pending = useRef(false)
  const [block, setBlock] = useState({ email: '', until: 0 })
  const [now, tick] = useState(Date.now)
  const [email, setEmail] = useState('')
  const seconds = block.email === email ? Math.max(0, Math.ceil((block.until - now) / 1000)) : 0
  const counting = seconds > 0
  useEffect(() => {
    if (!counting) return
    const timer = setInterval(() => tick(Date.now()), 500)
    return () => clearInterval(timer)
  }, [counting])

  if (auth.status === 'authenticated') return <Navigate to={from} replace />
  if (auth.status === 'initializing') return <p role="status">Provjera sesije…</p>

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending.current || counting) return
    const form = event.currentTarget
    const revision = tokenRevision()
    const { credentials, registration, errors } = validate(new FormData(form), register)
    setErrors(errors)
    notify('')
    if (Object.keys(errors).length) {
      event.currentTarget.querySelector<HTMLElement>('[name="' + Object.keys(errors)[0] + '"]')?.focus()
      return
    }
    pending.current = true
    setBusy(true)
    try {
      if (registration) {
        await auth.register(registration)
        if (!form.isConnected || revision !== tokenRevision()) return
        navigate('/login', { replace: true, state: { registered: true, from } })
      } else {
        const path = await auth.login(credentials, from)
        if (form.isConnected) navigate(path, { replace: true })
      }
    } catch (reason) {
      if (!form.isConnected || revision !== tokenRevision()) return
      const error = reason as ApiError
      if (error.code === 'SUPERSEDED') return
      if (error.status === 429 && error.retryAfter && Number.isSafeInteger(error.retryAfter)) {
        const start = Date.now()
        tick(start)
        setBlock({ email: credentials.email, until: start + error.retryAfter * 1000 })
      } else if (error.code === 'EMAIL_ALREADY_EXISTS') setErrors({ email: error.message })
      else if (error.fields) {
        setErrors(error.fields)
        notify(error.message)
      } else notify(error.message || 'Server nije dostupan. Pokušajte ponovo.')
    } finally {
      pending.current = false
      setBusy(false)
    }
  }

  function field(name: keyof Fields, label: string, autocomplete = 'off', wide = false) {
    return <div className={wide ? 'wide' : ''}>
      <label htmlFor={name}>{label}</label>
      {name === 'gender' ?
        <select name={name} id={name} required aria-describedby="gender-error">
          <option value="">Odaberite</option><option value="MALE">Muški</option>
          <option value="FEMALE">Ženski</option><option value="OTHER">Drugo</option>
        </select> : name === 'password' || name === 'confirm' ?
        <Password name={name} register={register} /> :
        <input name={name} id={name} required autoComplete={autocomplete}
          type={name === 'date_of_birth' ? 'date' : name === 'email' ? 'email' : 'text'}
          onChange={name === 'email' ? e => setEmail(e.target.value.trim().toLowerCase()) : undefined}
          aria-describedby={name + '-error'} />}
      <small id={name + '-error'} role={errors[name] ? 'alert' : undefined}>{errors[name]}</small>
    </div>
  }
  return <main className="auth">
    <aside><strong>△ Planinarske staze</strong><div>Pronađi svoj<br/>sljedeći vrh.</div></aside>
    <section className={register ? 'signup' : ''}>
      <h1>{register ? 'Registracija' : 'Prijava'}</h1>
      <p>{register ? 'Popunite sva polja za novi nalog.' : state?.registered ?
        'Nalog je kreiran. Prijavite se.' : 'Dobro došli nazad na stazu.'}</p>
      <form noValidate onSubmit={submit}>
        <fieldset disabled={busy}>
          {register && field('first_name', 'Ime', 'given-name')}
          {register && field('last_name', 'Prezime', 'family-name')}
          {field('email', 'Email', 'email', true)}
          {field('password', register ? 'Lozinka (12–128 znakova)' : 'Lozinka')}
          {register && <>
            {field('confirm', 'Potvrda lozinke')}
            {field('date_of_birth', 'Datum rođenja', 'bday')}
            {field('gender', 'Pol')}
            {field('country', 'Država', 'country-name', true)}
            {field('street', 'Ulica', 'address-line1')}
            {field('street_number', 'Broj')}
          </>}
        </fieldset>
        {message && <p role="alert">{message}</p>}
        {counting && <p role="timer">Prijava je blokirana još {Math.floor(seconds / 60)}:{String(seconds % 60).padStart(2, '0')}</p>}
        <button className="primary" disabled={busy || counting}>{busy ? 'Slanje…' : register ? 'Kreiraj nalog' : 'Prijavi se'}</button>
      </form>
      <p>{register ? 'Već imate nalog?' : 'Nemate nalog?'} <Link state={{ from }} to={register ? '/login' : '/register'}>
        {register ? 'Prijavite se' : 'Registrujte se'}</Link></p>
      <Link className="health-link" to="/health">Status sistema</Link>
    </section>
  </main>
}
