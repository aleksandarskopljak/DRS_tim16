import { useEffect, useRef, useState, type ReactNode } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { validImage } from '../api/profile'
import { createTrail, getTrail, trailFields, updateTrail, uploadTrailImage } from '../api/trails'
import { useAuth } from '../hooks/useAuth'
import { tokenRevision } from '../services/token'
import type { ApiError } from '../types/auth'
import {
  difficultyLabels, flagLabels, seasonLabels, timeOfDayLabels, trailFlags, trailTypeLabels,
  type Trail, type TrailField, type TrailInput, type TrailUpdate,
} from '../types/trail'
import { trailId } from '../utils/trail'
import { validateTrail, type Errors } from '../utils/validate'
import './trails.css'

const choices: Partial<Record<TrailField, Record<string, string>>> = {
  trail_type: trailTypeLabels, difficulty: difficultyLabels,
  recommended_season: seasonLabels, recommended_time_of_day: timeOfDayLabels,
}

const labels: Record<Exclude<TrailField, typeof trailFlags[number]>, string> = {
  name: 'Naziv', mountain_range: 'Planina', trail_type: 'Tip staze', difficulty: 'Težina',
  length_km: 'Dužina (km)', elevation_gain_m: 'Ukupan uspon (m)',
  estimated_duration_minutes: 'Procijenjeno trajanje (min)', highest_point_m: 'Najviša tačka (m)',
  highest_point_lat: 'Geografska širina najviše tačke', highest_point_lng: 'Geografska dužina najviše tačke',
  recommended_season: 'Preporučena sezona', recommended_time_of_day: 'Preporučeno doba dana',
  max_group_size: 'Najveća grupa', equipment: 'Oprema', route_description: 'Opis rute',
}

const long = new Set<TrailField>(['equipment', 'route_description'])

function changes(original: Trail, input: TrailInput): TrailUpdate {
  return Object.fromEntries(trailFields.filter(field => input[field] !== original[field])
    .map(field => [field, input[field]]))
}

export default function TrailFormPage() {
  const { user } = useAuth()
  const { id } = useParams()
  const revision = tokenRevision()
  return user && <TrailForm key={revision + ':' + (id ?? 'new')} revision={revision} userId={user.id}
    id={id === undefined ? undefined : trailId(id)} />
}

function TrailForm({ revision, userId, id }: { revision: number; userId: number; id?: number | null }) {
  const navigate = useNavigate()
  const editing = id !== undefined
  const [original, setOriginal] = useState<Trail>()
  const [loadError, setLoadError] = useState(id === null ? 'Staza nije pronađena.' : '')
  const [forbidden, setForbidden] = useState(false)
  const [retry, setRetry] = useState(0)
  const [pending, setPending] = useState(false)
  const [errors, setErrors] = useState<Errors>({})
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const lock = useRef(false)
  const image = useRef<HTMLInputElement>(null)

  useEffect(() => {
    if (id === undefined || id === null) return
    let active = true
    const current = () => active && revision === tokenRevision()
    getTrail(id).then(trail => {
      if (!current()) return
      if (trail.author.id !== userId) setForbidden(true)
      else setOriginal(trail)
    }).catch((reason: ApiError) => {
      if (current()) setLoadError(reason.message || 'Učitavanje nije uspjelo.')
    })
    return () => { active = false }
  }, [id, revision, retry, userId])

  async function save(input: TrailInput, file: File | undefined) {
    if (lock.current || revision !== tokenRevision()) return
    const update = original && changes(original, input)
    if (update && !Object.keys(update).length && !file) {
      setNotice('Nema izmjena za čuvanje.')
      return
    }
    lock.current = true
    setPending(true)
    let saved: Trail | undefined
    try {
      let message = ''
      if (!original) ({ trail: saved, message } = await createTrail(input))
      else if (update && Object.keys(update).length) ({ trail: saved, message } = await updateTrail(original.id, update))
      else saved = original
      if (revision !== tokenRevision()) return
      if (file) {
        try {
          message = (await uploadTrailImage(saved.id, file)).message
        } catch (reason) {
          if (revision !== tokenRevision()) return
          const failure = reason as ApiError
          message = 'Staza je sačuvana, ali slika nije: ' + (failure.fields?.image || failure.message)
        }
        if (revision !== tokenRevision()) return
      }
      navigate('/trails/' + saved.id, { replace: editing, state: { notice: message } })
    } catch (reason) {
      if (revision !== tokenRevision()) return
      const failure = reason as ApiError
      if (failure.status === 403) setForbidden(true)
      setErrors(failure.fields ?? {})
      setError(failure.fields?.body || failure.message || 'Čuvanje nije uspjelo.')
    } finally {
      lock.current = false
      if (revision === tokenRevision()) setPending(false)
    }
  }

  function field(name: Exclude<TrailField, typeof trailFlags[number]>): ReactNode {
    const props = {
      name, id: name, required: true, defaultValue: original ? String(original[name]) : '',
      'aria-invalid': !!errors[name], 'aria-describedby': name + '-error',
    }
    const options = choices[name]
    return <div key={name} className={'trails-field' + (long.has(name) ? ' trails-wide' : '')}>
      <label htmlFor={name}>{labels[name]}</label>
      {options ? <select {...props}>
        <option value="">Odaberite…</option>
        {Object.entries(options).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
      </select> : long.has(name) ? <textarea {...props} rows={name === 'route_description' ? 8 : 4} />
        : <input {...props} type={['name', 'mountain_range'].includes(name) ? 'text' : 'number'} step="any" />}
      <small className="trails-field-error" id={name + '-error'} aria-live="polite">{errors[name]}</small>
    </div>
  }

  const title = editing ? 'Izmjena staze' : 'Nova staza'
  const ready = !editing || !!original

  const back = editing && id ? '/trails/' + id : '/trails'

  return <main className="trails-page">
    <header className="trails-hero">
      <div className="trails-hero-inner">
        <div>
          <Link className="trails-back" to={back}>← Nazad</Link>
          <h1>{title}</h1>
          <p>{editing ? 'Promijenite podatke o stazi i sačuvajte izmjene.' : 'Opišite rutu da bi je planinari lakše pronašli.'}</p>
        </div>
      </div>
    </header>
    <section className="trails-content">
    {forbidden ? <p className="trails-error" role="alert">Možete mijenjati samo staze koje ste vi kreirali.</p>
      : !ready ? loadError ? <div>
        <p className="trails-error" role="alert">{loadError}</p>
        {id !== null && <button className="trails-btn trails-btn-outline"
          onClick={() => { setLoadError(''); setRetry(n => n + 1) }}>Pokušaj ponovo</button>}
      </div> : <p role="status">Učitavanje staze…</p>
      : <form className="trails-form" noValidate onSubmit={event => {
        event.preventDefault()
        const { trail, errors } = validateTrail(new FormData(event.currentTarget))
        const file = image.current?.files?.[0]
        if (file && !validImage(file)) errors.image = 'Odaberite nepraznu JPEG ili PNG sliku do 5 MiB.'
        setErrors(errors)
        setError('')
        setNotice('')
        if (trail && !Object.keys(errors).length) void save(trail, file)
      }}>
        {error && <p className="trails-error" role="alert">{error}</p>}
        {notice && <p className="trails-notice" role="status">{notice}</p>}
        {pending && <p role="status">Čuvanje staze…</p>}
        <fieldset className="trails-fields" disabled={pending}>
          {(Object.keys(labels) as (keyof typeof labels)[]).map(field)}
          <div className="trails-wide trails-flags">
            {trailFlags.map(flag => <label key={flag}>
              <input type="checkbox" name={flag} defaultChecked={original?.[flag] ?? false} /> {flagLabels[flag]}
            </label>)}
          </div>
          <div className="trails-field trails-wide">
            <label htmlFor="image">{original?.image ? 'Zamijeni fotografiju' : 'Fotografija'} (opciono, JPEG ili PNG do 5 MiB)</label>
            <input ref={image} id="image" type="file" accept="image/jpeg,image/png"
              aria-invalid={!!errors.image} aria-describedby="image-error" />
            <small className="trails-field-error" id="image-error" aria-live="polite">{errors.image}</small>
          </div>
          <div className="trails-wide trails-form-actions">
            <Link className="trails-btn trails-btn-outline" to={back}>Otkaži</Link>
            <button className="trails-btn trails-btn-primary">
              {pending ? 'Čuvanje…' : editing ? 'Sačuvaj izmjene' : 'Kreiraj stazu'}
            </button>
          </div>
        </fieldset>
      </form>}
    </section>
  </main>
}
