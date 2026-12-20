import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, expect, it, vi } from 'vitest'
import App from '../App'
import { AuthProvider } from '../context/AuthProvider'
import { useAuth } from '../hooks/useAuth'
import { clearToken, setToken } from '../services/token'
import type { CurrentUserResponse, UserRole } from '../types/auth'
import { returnPath } from '../utils/returnPath'

afterEach(() => {
  cleanup()
  clearToken()
  sessionStorage.clear()
})

function confirmed(role: UserRole): CurrentUserResponse {
  return { user: { role, id: 1, first_name: 'Ana', last_name: 'Ivić',
    email: 'ana@example.org', profile_image: null, created_at: '2026-01-01T00:00:00Z' } }
}

function open(path: string, verify?: () => Promise<CurrentUserResponse>) {
  render(<MemoryRouter initialEntries={[path]}>
    <AuthProvider verify={verify}><App /></AuthProvider>
  </MemoryRouter>)
}

it('requires a provider', () => {
  function Probe() {
    useAuth()
    return null
  }
  expect(() => render(<Probe />)).toThrow('AuthProvider')
})

it('redirects anonymous users', () => {
  open('/protected')
  expect(screen.getByText('Prijava')).toBeTruthy()
})

it('hides content until verification completes', () => {
  setToken(crypto.randomUUID())
  open('/protected', () => new Promise(() => {}))
  expect(screen.getByRole('status')).toBeTruthy()
  expect(screen.queryByText('Zaštićena ruta')).toBeNull()
})

it.each([
  ['/admin', 'ADMIN', 'Administratorski panel'],
  ['/admin', 'AUTHOR', 'Pristup nije dozvoljen'],
  ['/protected', 'HIKER', 'Zaštićena ruta'],
] as const)('checks %s for %s', async (path, role, title) => {
  sessionStorage.setItem('role', 'ADMIN')
  setToken(crypto.randomUUID())
  open(path, async () => confirmed(role))
  expect(await screen.findByText(title)).toBeTruthy()
})

it('allows retry without assuming logout', async () => {
  setToken(crypto.randomUUID())
  const verify = vi.fn().mockRejectedValueOnce(new Error()).mockResolvedValue(confirmed('ADMIN'))
  open('/admin', verify)
  fireEvent.click(await screen.findByRole('button'))
  expect(await screen.findByText('Administratorski panel')).toBeTruthy()
})

it('does not trust storage without verification', () => {
  setToken(crypto.randomUUID())
  open('/admin')
  expect(screen.getByRole('alert')).toBeTruthy()
})

it('allows only known internal destinations', () => {
  for (const path of ['//example.org', 'https://example.org', '/%2fexample.org', '/\\example.org', null]) {
    expect(returnPath(path)).toBe('/')
  }
  expect(returnPath('/admin')).toBe('/admin')
  for (const path of ['/trails', '/trails/new', '/trails/7', '/trails/2147483647/edit']) {
    expect(returnPath(path)).toBe(path)
  }
  for (const path of ['/trails/0', '/trails/07', '/trails/1/delete', '/trails/12345678901', '/trails/new/edit']) {
    expect(returnPath(path)).toBe('/')
  }
})

vi.mock('../services/socket', () => ({
  default: { connect: vi.fn(), disconnect: vi.fn(), on: vi.fn(), off: vi.fn() },
}))
vi.mock('../api/health', () => ({
  getHealth: async () => ({ database: 'connected', redis: 'connected' }),
}))

it('shows the public health panel without a session', async () => {
  open('/health')
  expect(screen.getByText('PostgreSQL')).toBeTruthy()
  expect(screen.getByText('Redis')).toBeTruthy()
  await waitFor(() => expect(screen.getAllByText('Connected')).toHaveLength(4))
})

it.each([['/login', 'Prijava'], ['/register', 'Registracija'], ['/missing', 'Stranica nije pronađena']])(
  'displays public route %s', (path, title) => {
    open(path)
    expect(screen.getByText(title)).toBeTruthy()
  },
)

vi.mock('../services/adminSocket', () => ({ connectAdmin: vi.fn() }))
vi.mock('../api/admin', () => ({ listUsers: async () => [], listRequests: async () => [] }))
