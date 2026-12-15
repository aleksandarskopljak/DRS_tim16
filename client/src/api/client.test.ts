import { afterEach, expect, it, vi } from 'vitest'
import { AxiosError, AxiosHeaders, type InternalAxiosRequestConfig } from 'axios'
import { clearToken, getToken, setToken } from '../services/token'
import { getHealth } from './health'
import api from './client'

afterEach(() => {
  vi.restoreAllMocks()
  clearToken()
})

it('restores a session and removes it', async () => {
  const value = crypto.randomUUID()
  setToken(value)
  vi.resetModules()
  const restored = await import('../services/token')
  expect(restored.getToken()).toBe(value)
  restored.clearToken()
  expect(sessionStorage.length).toBe(0)
})

it('works in memory when storage is blocked', async () => {
  vi.spyOn(window, 'sessionStorage', 'get').mockImplementation(() => { throw new Error() })
  vi.resetModules()
  const memory = await import('../services/token')
  expect(memory.getToken()).toBeNull()
  const value = crypto.randomUUID()
  memory.setToken(value)
  expect(memory.getToken()).toBe(value)
  memory.clearToken()
  expect(memory.getToken()).toBeNull()
})

function reply(config: InternalAxiosRequestConfig, status: number, code = '') {
  return { config, status, statusText: '', headers: new AxiosHeaders({ 'retry-after': '60' }),
    data: { error: { code, message: 'Greška', fields: { email: 'Greška' } } } }
}

it.each([
  ['/auth/me', true], ['/auth/login', false], ['/auth/register', false],
  ['https://example.org/api/auth/me', false], ['//example.org/api', false],
  ['/../outside', false], ['/health/dependencies', false],
] as const)('limits credentials for %s', async (path, allowed) => {
  const value = crypto.randomUUID()
  setToken(value)
  const response = await api.get(path, { adapter: async config => reply(config, 200) })
  expect(response.config.headers.get('Authorization')).toBe(allowed ? 'Bearer ' + value : undefined)
})

it('rejects external base overrides for credentials', async () => {
  setToken(crypto.randomUUID())
  const response = await api.get('/auth/me', {
    baseURL: 'https://example.org/api', adapter: async config => reply(config, 200),
  })
  expect(response.config.headers.has('Authorization')).toBe(false)
})

it.each([
  ['/auth/login', 401, 'INVALID_CREDENTIALS', false],
  ['/auth/me', 401, 'TOKEN_EXPIRED', true],
  ['/auth/me', 401, 'TOKEN_REVOKED', true],
  ['/auth/me', 503, 'SERVICE_UNAVAILABLE', false],
  ['/auth/login', 429, 'LOGIN_TEMPORARILY_BLOCKED', false],
  ['/auth/register', 400, 'VALIDATION_ERROR', false],
] as const)('normalizes %s %s %s', async (path, status, code, cleared) => {
  const value = crypto.randomUUID()
  setToken(value)
  const adapter = vi.fn(async (config: InternalAxiosRequestConfig) => {
    throw new AxiosError('private', undefined, config, undefined, reply(config, status, code))
  })
  await expect(api.get(path, { adapter })).rejects.toEqual({
    code, status, message: 'Greška', fields: { email: 'Greška' }, retryAfter: 60,
  })
  expect(adapter).toHaveBeenCalledOnce()
  expect(getToken()).toBe(cleared ? null : value)
})

it('keeps a newer session after a late rejection', async () => {
  setToken(crypto.randomUUID())
  const next = crypto.randomUUID()
  await expect(api.get('/auth/me', { adapter: async config => {
    setToken(next)
    throw new AxiosError('', undefined, config, undefined, reply(config, 401, 'TOKEN_REVOKED'))
  } })).rejects.toMatchObject({ status: 401 })
  expect(getToken()).toBe(next)
})

it('preserves health responses on 503', async () => {
  const original = api.defaults.adapter
  try {
    api.defaults.adapter = async config => {
      expect(config.validateStatus?.(503)).toBe(true)
      return { ...reply(config, 503), data: { status: 'degraded' } }
    }
    expect(await getHealth()).toEqual({ status: 'degraded' })
  } finally {
    api.defaults.adapter = original
  }
})

it('checks normalized paths, absolute URLs and other ports before attaching credentials', async () => {
  setToken(crypto.randomUUID())
  for (const url of ['/x/../../outside', '/%2e%2e/outside', 'https://example.org/api/me',
    '//example.org/api/me', 'http://localhost:5001/api/me', '/x/../auth/login']) {
    const response = await api.get(url, { adapter: async config => reply(config, 200) })
    expect(response.config.headers.has('Authorization')).toBe(false)
  }
})
