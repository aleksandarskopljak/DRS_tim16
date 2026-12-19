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
  profile_image: null, role: 'HIKER' as UserRole, created_at: '2026-01-01T10:00:00Z' }
const pending = { id: 2, user_id: 1, status: 'PENDING', created_at: user.created_at,
  reviewed_at: null, rejection_reason: null }
const approved = { ...pending, status: 'APPROVED', reviewed_at: '2026-02-01T10:00:00Z' }

function mount(role: UserRole = 'HIKER') {
  setToken('test')
  render(<MemoryRouter initialEntries={['/role-requests']}>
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
})

it('allows one authenticated resubmission after rejection', async () => {
  let posts = 0
  api.defaults.adapter = async config => {
    expect(config.headers.get('Authorization')).toBe('Bearer test')
    if (config.method === 'get') {
      expect(config.url).toBe('/role-requests/me')
      return reply(config, { role_requests: [{ ...approved, id: 1, status: 'REJECTED',
        rejection_reason: 'Nedostaju podaci' }] })
    }
    posts++
    expect(config.url).toBe('/role-requests')
    expect(config.data).toBe('{}')
    return reply(config, { role_request: pending, message: 'Poslato' }, 201)
  }
  mount()
  await screen.findByText(/Nedostaju podaci/)
  expect(document.querySelectorAll('time')).toHaveLength(2)
  const button = screen.getByText('Podnesi novi zahtjev')
  fireEvent.click(button)
  fireEvent.click(button)
  await screen.findByText(/PENDING/)
  expect(posts).toBe(1)
  expect(screen.queryByText(/Podnesi/)).toBeNull()
})

it('reloads history on 409', async () => {
  let conflict = false
  api.defaults.adapter = async config => {
    if (config.method === 'post') {
      conflict = true
      throw new AxiosError('', undefined, config, undefined, reply(config,
        { error: { code: 'ROLE_REQUEST_ALREADY_PENDING' } }, 409))
    }
    return reply(config, { role_requests: conflict ? [pending] : [] })
  }
  mount()
  fireEvent.click(await screen.findByText('Podnesi zahtjev'))
  await screen.findByText(/PENDING/)
  screen.getByText(/već na čekanju/)
  expect(screen.queryByText(/Podnesi/)).toBeNull()
})

it('requires auth confirmation and updates the home page after retry', async () => {
  let confirmed = false
  api.defaults.adapter = async config => config.url === '/auth/me'
    ? reply(config, { user: confirmed ? { ...user, role: 'AUTHOR' } : user })
    : reply(config, { role_requests: [approved] })
  mount()
  await screen.findByRole('alert')
  expect(screen.queryByText(/Podnesi/)).toBeNull()
  confirmed = true
  fireEvent.click(screen.getByText('Osvježi status'))
  await screen.findByText(/Već imate/)
  screen.getByText(/APPROVED/)
  fireEvent.click(screen.getByText(/Početna/))
  await screen.findByText(/Ivić · AUTHOR/)
})

it('shows history only for an author', async () => {
  api.defaults.adapter = async config => reply(config, { role_requests: [] })
  mount('AUTHOR')
  await screen.findByText(/Još nemate/)
  expect(screen.queryByText(/Podnesi/)).toBeNull()
})

it('blocks admin access', async () => {
  const adapter = vi.fn()
  api.defaults.adapter = adapter
  mount('ADMIN')
  await screen.findByText('Pristup nije dozvoljen')
  expect(adapter).not.toHaveBeenCalled()
})

it('rejects history belonging to another user', async () => {
  api.defaults.adapter = async config => reply(config, { role_requests: [{ ...pending, user_id: 9 }] })
  mount()
  await screen.findByText('Neispravan odgovor servera.')
  expect(screen.queryByText(/PENDING/)).toBeNull()
})

it('ignores a late author confirmation after session replacement', async () => {
  let finish!: () => void
  const gate = new Promise<void>(resolve => { finish = resolve })
  api.defaults.adapter = async config => {
    if (config.url === '/auth/me') {
      await gate
      return reply(config, { user: { ...user, role: 'AUTHOR' } })
    }
    return reply(config, { role_requests: config.headers.get('Authorization') === 'Bearer test' ? [approved] : [] })
  }
  mount()
  await screen.findByText(/APPROVED/)
  await act(async () => setToken('new'))
  await screen.findByText(/Još nemate/)
  await act(async () => finish())
  screen.getByText('Podnesi zahtjev')
})
