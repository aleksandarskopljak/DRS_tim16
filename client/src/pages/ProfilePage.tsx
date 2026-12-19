import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { downloadImage, getUserProfile, updateUserProfile, uploadImage, validImage } from '../api/profile'
import { useAuth } from '../hooks/useAuth'
import { tokenRevision } from '../services/token'
import type { ApiError } from '../types/auth'
import type { ProfileFields, ProfileMutationResponse, UserProfile } from '../types/profile'
import { validateProfile, type Errors } from '../utils/validate'
import './auth.css'

const labels: Record<keyof ProfileFields, string> = {
  first_name: 'Ime', last_name: 'Prezime', email: 'Email',
  date_of_birth: 'Datum rođenja', gender: 'Pol', country: 'Država',
  street: 'Ulica', street_number: 'Broj',
}

function Portrait({ id, revision }: { id: number; revision: number }) {
  const [url, setUrl] = useState('')
  const [error, setError] = useState('')
  const [retry, setRetry] = useState(0)
  useEffect(() => {
    let active = true
    let src: string | undefined
    downloadImage(id).then(blob => {
      if (!active || tokenRevision() !== revision) return
      src = URL.createObjectURL(blob)
      setUrl(src)
    }).catch(() => {
      if (active && tokenRevision() === revision) setError('Slika nije dostupna.')
    })
    return () => {
      active = false
      if (src) URL.revokeObjectURL(src)
    }
  }, [id, revision, retry])
  if (error) return <p role="alert">{error}
    <button onClick={() => { setUrl(''); setError(''); setRetry(n => n + 1) }}>Ponovo učitaj sliku</button>
  </p>
  return url ? <img src={url} alt="Profilna slika" width="96" height="96"
    onError={() => setError('Slika se ne može prikazati.')}
    style={{ borderRadius: '50%', objectFit: 'cover' }} /> : <p role="status">Učitavanje slike…</p>
}

export default function ProfilePage() {
  const { user } = useAuth()
  const revision = tokenRevision()
  return user && <Profile key={revision} revision={revision} id={user.id} />
}

function Profile({ revision, id }: { revision: number; id: number }) {
  const { refreshUser } = useAuth()
  const [user, setUser] = useState<UserProfile>()
  const [retry, setRetry] = useState(0)
  const [pending, setPending] = useState('')
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [errors, setErrors] = useState<Errors>({})
  const [imageVersion, setImageVersion] = useState(0)
  const [formVersion, setFormVersion] = useState(0)

  useEffect(() => {
    let active = true
    getUserProfile().then(({ user }) => {
      if (!active || revision !== tokenRevision()) return
      if (id !== user.id) throw new Error('Neispravan odgovor servera.')
      setUser(user)
    }).catch(reason => {
      if (active && revision === tokenRevision()) setError(reason.message || 'Profil nije dostupan.')
    })
    return () => { active = false }
  }, [id, revision, retry])

  async function save(request: () => Promise<ProfileMutationResponse>, image: boolean) {
    if (pending || revision !== tokenRevision()) return
    setPending(image ? 'Slanje slike…' : 'Čuvanje izmjena…')
    try {
      const result = await request()
      if (revision !== tokenRevision()) return
      if (result.user.id !== id) throw new Error('Neispravan odgovor servera.')
      setUser(result.user)
      refreshUser(result.user)
      if (image) setImageVersion(n => n + 1)
      else setFormVersion(n => n + 1)
      setSuccess(result.message)
    } catch (reason) {
      if (revision !== tokenRevision()) return
      const failure = reason as ApiError
      if (failure.code === 'EMAIL_ALREADY_EXISTS' || (!image && failure.status === 409)) {
        setErrors({ email: 'Email adresa je već zauzeta.' })
      } else {
        setErrors(failure.fields ?? {})
      }
      setError(failure.fields?.image || failure.message || 'Čuvanje nije uspjelo.')
    } finally {
      if (revision === tokenRevision()) setPending('')
    }
  }

  return <main className="auth">
    <aside><strong>△ Planinarske staze</strong></aside>
    <section className="signup">
      <Link to="/">← Početna</Link>
      <h1>Moj profil</h1>
      {error && <p role="alert">{error}</p>}
      {(pending || success) && <p role="status">{pending || success}</p>}
      {!user ? error
        ? <button onClick={() => { setError(''); setRetry(n => n + 1) }}>Pokušaj ponovo</button>
        : <p role="status">Učitavanje profila…</p>
        : <>
          {user.profile_image && <Portrait key={'image-' + imageVersion} id={id} revision={revision} />}
          <label htmlFor="image">{user.profile_image ? 'Promijeni' : 'Dodaj'} profilnu sliku (JPEG ili PNG, do 5 MiB)</label>
          <input id="image" type="file" accept="image/jpeg,image/png" disabled={!!pending}
            onChange={event => {
              const file = event.target.files?.[0]
              event.target.value = ''
              if (!file) return
              setSuccess('')
              setError('')
              if (!validImage(file)) return setError('Odaberite nepraznu JPEG ili PNG sliku do 5 MiB.')
              void save(() => uploadImage(file), true)
            }} />
          <form key={formVersion} noValidate onSubmit={event => {
            event.preventDefault()
            const { profile, errors } = validateProfile(new FormData(event.currentTarget))
            setSuccess('')
            setError('')
            setErrors(errors)
            if (profile && !Object.keys(errors).length) void save(() => updateUserProfile(profile), false)
          }}>
            <fieldset disabled={!!pending}>
              {(Object.keys(labels) as (keyof ProfileFields)[]).map(name => {
                const props = { name, id: name, required: true, defaultValue: user[name],
                  'aria-invalid': !!errors[name], 'aria-describedby': name + '-error' }
                return <div key={name}>
                  <label htmlFor={name}>{labels[name]}</label>
                  {name === 'gender' ? <select {...props}>
                    <option value="MALE">Muški</option>
                    <option value="FEMALE">Ženski</option>
                    <option value="OTHER">Drugo</option>
                  </select> : <input {...props} type={name === 'date_of_birth' ? 'date' : name === 'email' ? 'email' : 'text'} />}
                  <small id={name + '-error'} aria-live="polite">{errors[name]}</small>
                </div>
              })}
              <button className="primary wide">Sačuvaj izmjene</button>
            </fieldset>
          </form>
        </>}
    </section>
  </main>
}
