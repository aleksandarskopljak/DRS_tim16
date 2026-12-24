import { afterEach, expect, it, vi } from 'vitest'
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { AxiosError, type InternalAxiosRequestConfig } from 'axios'
import App from '../App'
import api from '../api/client'
import { AuthProvider } from '../context/AuthProvider'
import { clearToken, setToken } from '../services/token'
import type { UserRole } from '../types/auth'

const original = api.defaults.adapter
const user = { id: 1, first_name: 'Ana', last_name: 'Ivić', email: 'ana@example.org',
  profile_image: null, created_at: '2026-01-01T10:00:00Z' }
const trail = {
  id: 7, name: 'Rtanj', mountain_range: 'Karpati', trail_type: 'SUMMIT', difficulty: 'MEDIUM',
  length_km: 12.35, elevation_gain_m: 900, estimated_duration_minutes: 240, highest_point_m: 1565,
  highest_point_lat: 43.776, highest_point_lng: 21.893, recommended_season: 'SUMMER',
  recommended_time_of_day: 'MORNING', max_group_size: 12, equipment: 'Cipele', route_description: 'Uspon preko Šiljka',
  is_marked: true, has_water_source: false, has_mountain_hut: false, kid_friendly: true, pet_friendly: false,
  image: null, author: { id: 3, first_name: 'Marko', last_name: 'Marković' },
  created_at: '2026-12-20T10:00:00Z', updated_at: '2026-12-20T10:00:00Z',
}
const own = { ...trail, author: { id: 1, first_name: 'Ana', last_name: 'Ivić' } }

function mount(path: string, role: UserRole = 'HIKER') {
  setToken('test')
  render(<MemoryRouter initialEntries={[path]}>
    <AuthProvider verify={async () => ({ user: { ...user, role } })}><App /></AuthProvider>
  </MemoryRouter>)
}

function reply(config: InternalAxiosRequestConfig, data: unknown, status = 200) {
  return { config, headers: {}, status, statusText: '', data }
}

function interactionReply(config: InternalAxiosRequestConfig) {
  if (config.method !== 'get') return undefined
  if (config.url === '/trails/7/weather') return reply(config, {}, 503)

  if (config.url === '/trails/7/ratings') {
    return reply(config, {
      trail_id: 7,
      average_rating: null,
      rating_count: 0,
      my_rating: null,
    })
  }

  if (config.url === '/trails/7/comments') {
    return reply(config, {
      comments: [],
    })
  }

  if (config.url === '/trails/7/favorite') {
    return reply(config, {
      trail_id: 7,
      is_favorite: false,
    })
  }

  return undefined
}

function fill(values: Record<string, string>) {
  for (const [name, value] of Object.entries(values)) {
    fireEvent.change(document.getElementById(name)!, { target: { value } })
  }
}

const valid = {
  name: 'Nova', mountain_range: 'Stara planina', trail_type: 'RIDGE', difficulty: 'HARD',
  length_km: '8.5', elevation_gain_m: '700', estimated_duration_minutes: '180', highest_point_m: '2169',
  highest_point_lat: '43.38', highest_point_lng: '22.68', recommended_season: 'SUMMER',
  recommended_time_of_day: 'MORNING', max_group_size: '10', equipment: 'Štapovi', route_description: 'Greben',
}

afterEach(() => {
  cleanup()
  clearToken()
  api.defaults.adapter = original
  vi.restoreAllMocks()
})

it('shows trails to a hiker without author actions', async () => {
  api.defaults.adapter = async config => {
    expect(config.url).toBe('/trails')
    expect(config.headers.get('Authorization')).toBe('Bearer test')
    return reply(config, { trails: [trail] })
  }
  mount('/trails')
  await screen.findByText('Rtanj')
  screen.getByText('Srednja')
  expect(screen.queryByText('Nova staza')).toBeNull()
  expect(screen.queryByText('Moje staze')).toBeNull()
})

it('lets an author switch to own trails', async () => {
  const urls: string[] = []
  api.defaults.adapter = async config => {
    urls.push(config.url!)
    return reply(config, { trails: config.url === '/trails/me' ? [] : [trail] })
  }
  mount('/trails', 'AUTHOR')
  await screen.findByText('Rtanj')
  screen.getByText('Nova staza')
  fireEvent.click(screen.getByText('Moje staze'))
  await screen.findByText('Još niste dodali nijednu stazu.')
  expect(urls).toEqual(['/trails', '/trails/me'])
})

it('sends a hiker away from the trail form', async () => {
  const adapter = vi.fn()
  api.defaults.adapter = adapter
  mount('/trails/new')
  await screen.findByText('Pristup nije dozvoljen')
  expect(adapter).not.toHaveBeenCalled()
})

it('hides edit and delete on a trail of another author', async () => {
  api.defaults.adapter = async config => {
    const interaction = interactionReply(config)
    if (interaction) return interaction

    return reply(config, { trail })
  }

  mount('/trails/7', 'AUTHOR')

  await screen.findByText('Uspon preko Šiljka')
  await screen.findByText('Staza još uvijek nema ocjena.')
  await screen.findByText('Još uvijek nema komentara.')

  await screen.findByRole(
    'button',
    { name: 'Dodaj u omiljene' }
  )

  screen.getByText('Pogodna za djecu')

  expect(screen.queryByText('Izmijeni')).toBeNull()
  expect(screen.queryByText('Obriši')).toBeNull()
})

it('asks for confirmation before deleting an own trail', async () => {
  const requests: { method: string; url: string }[] = []

  api.defaults.adapter = async config => {
    requests.push({
      method: config.method!,
      url: config.url!,
    })

    const interaction = interactionReply(config)
    if (interaction) return interaction

    if (
      config.method === 'delete' &&
      config.url === '/trails/7'
    ) {
      return reply(config, '', 204)
    }

    if (
      config.method === 'get' &&
      config.url === '/trails'
    ) {
      return reply(config, { trails: [] })
    }

    expect(config.method).toBe('get')
    expect(config.url).toBe('/trails/7')

    return reply(config, { trail: own })
  }

  const confirm = vi.spyOn(window, 'confirm')
    .mockReturnValueOnce(false)
    .mockReturnValueOnce(true)

  mount('/trails/7', 'AUTHOR')

  await screen.findByText(
    'Ne možete ocijeniti sopstvenu stazu.'
  )

  await screen.findByText(
    'Ne možete komentarisati sopstvenu stazu.'
  )

  fireEvent.click(await screen.findByText('Obriši'))

  expect(confirm).toHaveBeenCalledTimes(1)

  expect(requests).toHaveLength(4)

  expect(requests).toEqual(
    expect.arrayContaining([
      { method: 'get', url: '/trails/7' },
      { method: 'get', url: '/trails/7/ratings' },
      { method: 'get', url: '/trails/7/weather' },
      { method: 'get', url: '/trails/7/comments' },
    ])
  )

  expect(
    requests.filter(request => request.method === 'delete')
  ).toHaveLength(0)

  fireEvent.click(screen.getByText('Obriši'))

  await screen.findByText('Staza je obrisana.')

  expect(confirm).toHaveBeenCalledTimes(2)

  expect(
    requests.filter(request => request.method === 'delete')
  ).toEqual([
    { method: 'delete', url: '/trails/7' },
  ])
})

it('shows server field errors and locks submission while pending', async () => {
  let finish!: () => void
  const gate = new Promise<void>(resolve => { finish = resolve })
  let posts = 0
  api.defaults.adapter = async config => {
    posts++
    expect(config.url).toBe('/trails')
    expect(JSON.parse(config.data)).not.toHaveProperty('author_id')
    await gate
    throw new AxiosError('', undefined, config, undefined, reply(config, { error: {
      code: 'VALIDATION_ERROR', message: 'Podaci nisu ispravni.', fields: { name: 'Naziv je zauzet.' } } }, 400))
  }
  mount('/trails/new', 'AUTHOR')
  await screen.findByText('Kreiraj stazu')
  fill(valid)
  fireEvent.click(screen.getByText('Kreiraj stazu'))
  await screen.findByText('Čuvanje staze…')
  expect((screen.getByText('Čuvanje…').closest('fieldset') as HTMLFieldSetElement).disabled).toBe(true)
  fireEvent.click(screen.getByText('Čuvanje…'))
  await act(async () => finish())
  await screen.findByText('Naziv je zauzet.')
  expect(posts).toBe(1)
  expect(document.getElementById('name')!.getAttribute('aria-invalid')).toBe('true')
})

it('validates the form on the client before sending', async () => {
  const adapter = vi.fn()
  api.defaults.adapter = adapter
  mount('/trails/new', 'AUTHOR')
  await screen.findByText('Kreiraj stazu')
  fill({ ...valid, length_km: '0', elevation_gain_m: '1.5', name: ' ' })
  fireEvent.click(screen.getByText('Kreiraj stazu'))
  await screen.findByText('Dozvoljeno veće od 0 do 9999.99.')
  screen.getByText('Unesite cijeli broj.')
  screen.getByText('Obavezno polje.')
  expect(adapter).not.toHaveBeenCalled()
})

it('sends only changed fields when editing', async () => {
  api.defaults.adapter = async config => {
    const interaction = interactionReply(config)
    if (interaction) return interaction

    if (config.method === 'get') return reply(config, { trail: own })
    expect(config.method).toBe('patch')
    expect(JSON.parse(config.data)).toEqual({ name: 'Rtanj — Šiljak', kid_friendly: false })
    return reply(config, { message: 'Staza je uspješno ažurirana.', trail: { ...own, name: 'Rtanj — Šiljak' } })
  }
  mount('/trails/7/edit', 'AUTHOR')
  await screen.findByText('Sačuvaj izmjene')
  fill({ name: 'Rtanj — Šiljak' })
  fireEvent.click(screen.getByLabelText('Pogodna za djecu'))
  fireEvent.click(screen.getByText('Sačuvaj izmjene'))
  await screen.findByText('Staza je uspješno ažurirana.')
})

it('refuses to edit a trail of another author', async () => {
  api.defaults.adapter = async config => reply(config, { trail })
  mount('/trails/7/edit', 'AUTHOR')
  await screen.findByText(/samo staze koje ste vi kreirali/)
  expect(screen.queryByText('Sačuvaj izmjene')).toBeNull()
})

it('ignores a late list after the session changes', async () => {
  let finish!: () => void
  const gate = new Promise<void>(resolve => { finish = resolve })
  api.defaults.adapter = async config => {
    if (config.headers.get('Authorization') === 'Bearer test') {
      await gate
      return reply(config, { trails: [trail] })
    }
    return reply(config, { trails: [] })
  }
  mount('/trails')
  await screen.findByText('Učitavanje staza…')
  await act(async () => setToken('new'))
  await screen.findByText('Još nema staza.')
  await act(async () => finish())
  expect(screen.queryByText('Rtanj')).toBeNull()
})