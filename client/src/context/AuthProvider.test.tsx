import type { PropsWithChildren } from 'react'
import { act, cleanup, renderHook, waitFor } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { AxiosError, type InternalAxiosRequestConfig } from 'axios'
import api from '../api/client'
import { getCurrentUser } from '../api/auth'
import { useAuth } from '../hooks/useAuth'
import { clearToken, getToken, setToken } from '../services/token'
import { AuthProvider } from './AuthProvider'

const original = api.defaults.adapter
const user = { id: 1, first_name: 'Ana', last_name: 'Ivić', email: 'ana@example.org',
  role: 'HIKER', profile_image: null, created_at: '2026-01-01T00:00:00Z' }
const input = { email: user.email, password: crypto.randomUUID() }
const registration = { ...input, first_name: user.first_name, last_name: user.last_name,
  date_of_birth: '2000-01-01', gender: 'OTHER' as const, country: 'Srbija', street: 'Glavna',
  street_number: '1', role: 'ADMIN' }
const token = () => Array.from({ length: 3 }, () => crypto.randomUUID()).join('.')
const issued = () => ({ user, access_token: token(), token_type: 'Bearer' })

afterEach(() => {
  cleanup()
  clearToken()
  api.defaults.adapter = original
})

function mount(strict = false) {
  return renderHook(useAuth, { reactStrictMode: strict, wrapper: ({ children }: PropsWithChildren) => {
    const provider = <AuthProvider verify={getCurrentUser}>{children}</AuthProvider>
    return provider
  } }).result
}

function response(config: InternalAxiosRequestConfig, data: unknown, status = 200) {
  return { config, status, data, headers: {}, statusText: '' }
}

function fail(config: InternalAxiosRequestConfig, status: number, code: string): never {
  throw new AxiosError('', undefined, config, undefined,
    response(config, { error: { code, message: 'Greška' } }, status))
}

it('registers only allowed fields without creating a session', async () => {
  api.defaults.adapter = async config => {
    expect(config.url).toBe('/auth/register')
    expect(JSON.parse(config.data)).not.toHaveProperty('role')
    return response(config, { user, message: 'OK' }, 201)
  }
  const auth = mount()
  expect((await auth.current.register(registration)).user).toEqual(user)
  expect(auth.current.status).toBe('unauthenticated')
  expect(getToken()).toBeNull()
})

it.each([[409, 'EMAIL_ALREADY_EXISTS'], [400, 'VALIDATION_ERROR'], [503, 'SERVICE_UNAVAILABLE']] as const)(
  'registration reports %s', async (status, code) => {
    api.defaults.adapter = async config => fail(config, status, code)
    await expect(mount().current.register(registration)).rejects.toMatchObject({ status, code })
  },
)

it('uses confirmed identity, safe return and current logout token', async () => {
  const login = issued()
  api.defaults.adapter = async config => {
    if (config.url === '/auth/login') return response(config, login)
    expect(config.url).toBe('/auth/logout')
    expect(config.headers.get('Authorization')).toBe('Bearer ' + login.access_token)
    return response(config, { message: 'OK' })
  }
  const auth = mount()
  await act(async () => { expect(await auth.current.login(input, '//example.org')).toBe('/') })
  expect(auth.current.user).toEqual(user)
  await act(async () => { await auth.current.logout() })
  expect(getToken()).toBeNull()
  expect(auth.current.user).toBeNull()
})

it.each([null, { ...issued(), access_token: 'bad' }, { ...issued(), user: { ...user, role: 'unknown' } }])(
  'rejects malformed login %#', async data => {
    api.defaults.adapter = async config => response(config, data)
    await expect(mount().current.login(input)).rejects.toMatchObject({ code: 'INVALID_RESPONSE' })
    expect(getToken()).toBeNull()
  },
)

it.each([[401, 'INVALID_CREDENTIALS'], [429, 'LOGIN_TEMPORARILY_BLOCKED'], [503, 'SERVICE_UNAVAILABLE']] as const)(
  'does not invent a delay or retry login %s', async (status, code) => {
    const adapter = vi.fn(async (config: InternalAxiosRequestConfig) => fail(config, status, code))
    api.defaults.adapter = adapter
    await expect(mount().current.login(input)).rejects.toEqual({ status, code, message: 'Greška' })
    expect(adapter).toHaveBeenCalledOnce()
  },
)

it.each(['TOKEN_REVOKED', 'TOKEN_EXPIRED', 'UNAUTHORIZED'])('discards %s on restore', async code => {
  setToken(token())
  api.defaults.adapter = async config => fail(config, 401, code)
  const auth = mount()
  await waitFor(() => expect(auth.current.status).toBe('unauthenticated'))
  expect(getToken()).toBeNull()
})

it('keeps token on outage or invalid response and refreshes role on retry', async () => {
  const saved = token()
  setToken(saved)
  let reply: unknown = null
  api.defaults.adapter = async config => reply === null
    ? fail(config, 503, 'SERVICE_UNAVAILABLE') : response(config, reply)
  const auth = mount()
  await waitFor(() => expect(auth.current.status).toBe('unavailable'))
  for (const role of ['bad', 'HIKER', 'ADMIN']) {
    reply = { user: { ...user, role } }
    act(() => auth.current.retry?.())
    await waitFor(() => expect(auth.current.status).toBe(role === 'bad' ? 'unavailable' : 'authenticated'))
    expect(auth.current.user?.role).toBe(role === 'bad' ? undefined : role)
    expect(getToken()).toBe(saved)
  }
})

it.each([503, null])('retains session on unconfirmed logout %s', async status => {
  setToken(token())
  api.defaults.adapter = async config => {
    if (config.url === '/auth/me') return response(config, { user })
    if (status) fail(config, status, 'SERVICE_UNAVAILABLE')
    throw new AxiosError('offline', undefined, config)
  }
  const auth = mount()
  await waitFor(() => expect(auth.current.status).toBe('authenticated'))
  await expect(auth.current.logout()).rejects.toMatchObject({ status })
  expect(getToken()).toBeTruthy()
  act(() => auth.current.clearSession())
  expect(getToken()).toBeNull()
})

function deferredRequests() {
  const pending: ((data: unknown) => void)[] = []
  api.defaults.adapter = config => new Promise(resolve => {
    pending.push(data => resolve(response(config, data)))
  })
  return pending
}

it('ignores late StrictMode checks after token replacement', async () => {
  const pending = deferredRequests()
  setToken(token())
  const auth = mount(true)
  act(() => setToken(token()))
  expect(pending.length).toBe(3)
  await act(async () => pending.pop()?.({ user }))
  await act(async () => pending.forEach(done => done({ user: { ...user, role: 'ADMIN' } })))
  expect(auth.current.user?.role).toBe('HIKER')
})

it('keeps the latest login despite delayed login and logout', async () => {
  const pending = deferredRequests()
  const auth = mount()
  const first = auth.current.login(input)
  const second = auth.current.login(input, '/protected')
  await act(async () => { pending[1](issued()); expect(await second).toBe('/protected') })
  pending[0](issued())
  await expect(first).rejects.toMatchObject({ code: 'SUPERSEDED' })
  const out = auth.current.logout()
  const last = auth.current.login(input)
  const latest = issued()
  await act(async () => { pending[3](latest); await last })
  await act(async () => { pending[2]({ message: 'OK' }); await out })
  expect(getToken()).toBe(latest.access_token)
})

it('logout cancels an in-flight login', async () => {
  const pending = deferredRequests()
  const auth = mount()
  const login = auth.current.login(input)
  const out = auth.current.logout()
  await act(async () => { pending[1]({ message: 'OK' }); await out })
  pending[0](issued())
  await expect(login).rejects.toMatchObject({ code: 'SUPERSEDED' })
  expect(getToken()).toBeNull()
})
