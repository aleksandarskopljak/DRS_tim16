import { afterEach, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { AxiosError, type InternalAxiosRequestConfig } from 'axios'
import App from '../App'
import api from '../api/client'
import { downloadImage, validImage } from '../api/profile'
import { AuthProvider } from '../context/AuthProvider'
import { clearToken, getToken, setToken } from '../services/token'
import type { UserRole } from '../types/auth'

const original = api.defaults.adapter
const user = { id: 1, first_name: 'Ana', last_name: 'Ivić', email: 'ana@example.org',
  date_of_birth: '2000-02-29', gender: 'FEMALE', country: 'Srbija', street: 'Glavna',
  street_number: '12', profile_image: null, role: 'HIKER' as UserRole,
  created_at: '2026-01-01T10:00:00Z', updated_at: '2026-01-01T10:00:00Z' }

function mount(role: UserRole = 'HIKER') {
  setToken('test')
  render(<MemoryRouter initialEntries={['/profile']}>
    <AuthProvider verify={async () => ({ user: { ...user, role } })}><App /></AuthProvider>
  </MemoryRouter>)
}

function reply(config: InternalAxiosRequestConfig, data: unknown, status = 200) {
  return { config, headers: {}, status, statusText: '', data }
}

afterEach(() => {
  cleanup()
  clearToken()
  api.defaults.adapter = original
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

it('rejects admin before requesting the profile', async () => {
  const adapter = vi.fn()
  api.defaults.adapter = adapter
  mount('ADMIN')
  await screen.findByText('Pristup nije dozvoljen')
  expect(adapter).not.toHaveBeenCalled()
})

it('validates, handles email conflict and updates the session after saving', async () => {
  let patches = 0
  api.defaults.adapter = async config => {
    if (config.method === 'get') return reply(config, { user })
    if (++patches === 1) throw new AxiosError('', undefined, config, undefined,
      reply(config, { error: { code: 'EMAIL_ALREADY_EXISTS', message: 'Konflikt' } }, 409))
    return reply(config, { message: 'Sačuvano', user: { ...user, ...JSON.parse(config.data) } })
  }
  mount()
  const name = await screen.findByLabelText('Ime')
  const save = screen.getByText('Sačuvaj izmjene')
  fireEvent.change(name, { target: { value: '  ' } })
  fireEvent.click(save)
  screen.getByText('Obavezno polje.')
  expect(patches).toBe(0)
  fireEvent.change(name, { target: { value: ' Mila ' } })
  fireEvent.click(save)
  await screen.findByText('Email adresa je već zauzeta.')
  fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'Mila@example.org' } })
  fireEvent.click(save)
  await screen.findByText('Sačuvano')
  screen.getByDisplayValue('mila@example.org')
  fireEvent.click(screen.getByText(/Početna/))
  await screen.findByText('Mila Ivić · HIKER')
})

it('uploads multipart, fetches authenticated blobs and releases both URLs', async () => {
  const create = vi.fn().mockReturnValueOnce('blob:first').mockReturnValueOnce('blob:next')
  const revoke = vi.fn()
  vi.stubGlobal('URL', class extends URL {
    static createObjectURL = create
    static revokeObjectURL = revoke
  })
  const file = new File(['png'], 'file.png', { type: 'image/png' })
  const profile = { ...user, role: 'AUTHOR', profile_image: '/api/users/1/profile-image' }
  let body: FormData | undefined
  api.defaults.adapter = async config => {
    expect(config.headers.get('Authorization')).toBe('Bearer test')
    if (config.method === 'post') {
      body = config.data
      return reply(config, { message: 'Poslato', user: profile })
    }
    if (config.url === '/users/1/profile-image') {
      expect(config.responseType).toBe('blob')
      return reply(config, file)
    }
    return reply(config, { user: profile })
  }
  mount('AUTHOR')
  await screen.findByRole('img')
  const input = screen.getByLabelText(/Promijeni profilnu/)
  fireEvent.change(input, { target: { files: [new File(['x'], 'x.gif', { type: 'image/gif' })] } })
  screen.getByText(/Odaberite nepraznu/)
  expect(body).toBeUndefined()
  fireEvent.change(input, { target: { files: [file] } })
  await waitFor(() => expect(screen.getByRole('img').getAttribute('src')).toBe('blob:next'))
  expect(body?.get('image')).toBe(file)
  expect(revoke).toHaveBeenCalledWith('blob:first')
  cleanup()
  expect(revoke).toHaveBeenCalledWith('blob:next')

})

it('accepts JPEG up to exactly 5 MiB', () => {
  const blob = new Blob([new Uint8Array(5 * 1024 * 1024)], { type: 'image/jpeg' })
  expect(validImage(blob)).toBe(true)
  expect(validImage(new Blob([blob, 'x'], { type: blob.type }))).toBe(false)
})

it.each(['TOKEN_EXPIRED', 'TOKEN_REVOKED'])('decodes %s in blob errors', async code => {
  setToken('test')
  api.defaults.adapter = async config => {
    const data = new Blob([JSON.stringify({ error: { code } })], { type: 'application/json' })
    throw new AxiosError('', undefined, config, undefined, reply(config, data, 401))
  }
  await expect(downloadImage(1)).rejects.toMatchObject({ code })
  expect(getToken()).toBeNull()
})

it('keeps the replacement session on late blob rejection', async () => {
  setToken('old')
  api.defaults.adapter = async config => {
    setToken('new')
    const data = new Blob([JSON.stringify({ error: { code: 'TOKEN_REVOKED' } })])
    throw new AxiosError('', undefined, config, undefined, reply(config, data, 401))
  }
  await expect(downloadImage(1)).rejects.toMatchObject({ code: 'TOKEN_REVOKED' })
  expect(getToken()).toBe('new')
})

it('recovers from a browser image decoding error and releases the failed URL', async () => {
  const revoke = vi.fn()
  vi.stubGlobal('URL', class extends URL {
    static createObjectURL = vi.fn().mockReturnValueOnce('blob:bad').mockReturnValue('blob:good')
    static revokeObjectURL = revoke
  })
  api.defaults.adapter = async config => reply(config, config.responseType === 'blob'
    ? new Blob(['image'], { type: 'image/png' })
    : { user: { ...user, profile_image: '/api/users/1/profile-image' } })
  mount()
  fireEvent.error(await screen.findByRole('img'))
  screen.getByText('Slika se ne može prikazati.')
  fireEvent.click(screen.getByText('Ponovo učitaj sliku'))
  expect((await screen.findByRole('img')).getAttribute('src')).toBe('blob:good')
  expect(revoke).toHaveBeenCalledWith('blob:bad')
})
