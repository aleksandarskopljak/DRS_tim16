import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { AxiosError, type InternalAxiosRequestConfig } from 'axios'
import App from '../App'
import api from '../api/client'
import { AuthProvider } from '../context/AuthProvider'
import { clearToken, setToken } from '../services/token'
import type { UserRole } from '../types/auth'

const socket = vi.hoisted(() => {
  const events = new Map<string, () => void>()
  return { events, connect: vi.fn(), disconnect: vi.fn(),
    on: vi.fn((name: string, fn: () => void) => events.set(name, fn)),
    off: vi.fn((name: string, fn: () => void) => {
      if (events.get(name) === fn) events.delete(name)
    }) }
})
vi.mock('../services/socket', () => ({ default: {} }))
vi.mock('socket.io-client', () => ({ io: vi.fn(() => socket) }))
import { io } from 'socket.io-client'

const original = api.defaults.adapter
const admin = { id: 1, first_name: 'Ana', last_name: 'Ivić', email: 'ana@example.org',
  created_at: '2026-01-01T10:00:00Z', profile_image: null, role: 'ADMIN' as UserRole }
const user = { ...admin, id: 2, first_name: 'Mila', email: 'm@example.org', role: 'HIKER' }
const pending = { id: 5, user_id: 2, user, created_at: admin.created_at, reviewed_at: null,
  status: 'PENDING', rejection_reason: null, reviewed_by_id: null }
const reviewed = { ...pending, reviewed_at: '2026-02-01T10:00:00Z', reviewed_by_id: 1 }
const approved = { ...reviewed, status: 'APPROVED', user: { ...user, role: 'AUTHOR' } }
let items: (typeof pending | typeof approved)[] = []
let calls: InternalAxiosRequestConfig[] = []
function reply(config: InternalAxiosRequestConfig, data: unknown, status = 200) {
  return { config, headers: {}, status, statusText: '', data }
}

beforeEach(() => {
  vi.clearAllMocks()
  calls = []
  items = [pending]
  api.defaults.adapter = async config => {
    calls.push(config)
    if (config.method === 'delete') return reply(config, '', 204)
    if (config.method === 'post') {
      const result = config.url?.endsWith('/approve') ? approved : { ...reviewed,
        status: 'REJECTED', rejection_reason: JSON.parse(config.data).rejection_reason }
      items = [result]
      return reply(config, { role_request: result })
    }
    if (config.url === '/admin/users') return reply(config, { users: [admin, user] })
    return reply(config, { role_requests: items.filter(x => !config.params || config.params.status === x.status) })
  }
})
afterEach(() => {
  cleanup()
  clearToken()
  api.defaults.adapter = original
  vi.restoreAllMocks()
})

function mount(role: UserRole = 'ADMIN') {
  setToken('test-token')
  return render(<MemoryRouter initialEntries={['/admin']}>
    <AuthProvider verify={async () => ({ user: { ...admin, role } })}><App /></AuthProvider>
  </MemoryRouter>)
}

it.each(['AUTHOR', 'HIKER'] as const)('blocks %s before REST and socket', async role => {
  mount(role)
  await screen.findByText('Pristup nije dozvoljen')
  expect(io).not.toHaveBeenCalled()
  expect(calls).toHaveLength(0)
})

it('protects admins, confirms deletion and reloads users', async () => {
  mount()
  await screen.findByText('Ana Ivić · ADMIN')
  const button = screen.getByText('Obriši nalog')
  const confirm = vi.spyOn(window, 'confirm').mockReturnValueOnce(false).mockReturnValue(true)
  fireEvent.click(button)
  expect(calls.some(c => c.method === 'delete')).toBe(false)
  fireEvent.click(button)
  await screen.findByText(/nalog je obrisan/)
  expect(confirm).toHaveBeenCalledTimes(2)
  expect(calls.find(c => c.method === 'delete')?.url).toBe('/admin/users/2')
  expect(calls.filter(c => c.url === '/admin/users')).toHaveLength(2)
})

it('approves once and reloads both lists', async () => {
  mount()
  const button = await screen.findByText('Odobri')
  fireEvent.click(button)
  fireEvent.click(button)
  await screen.findByText('Mila Ivić · AUTHOR')
  expect(screen.queryByText('Odobri')).toBeNull()
  expect(calls.filter(c => c.method === 'post').map(c => c.url)).toEqual(['/admin/role-requests/5/approve'])
  expect(calls.filter(c => c.method === 'get')).toHaveLength(4)
})

it('validates, trims and displays a rejection', async () => {
  mount()
  fireEvent.click(await screen.findByText('Odbij'))
  const reason = screen.getByRole('textbox')
  for (const value of ['   ', 'x'.repeat(1001)]) {
    fireEvent.change(reason, { target: { value } })
    fireEvent.click(screen.getByText('Potvrdi odbijanje'))
    await screen.findByRole('alert')
  }
  expect(calls.some(c => c.method === 'post')).toBe(false)
  fireEvent.change(reason, { target: { value: '  Dopunite profil  ' } })
  fireEvent.click(screen.getByText('Potvrdi odbijanje'))
  await screen.findByText(/Razlog odbijanja · Dopunite profil/)
  screen.getByText(/Obrađen/)
  expect(JSON.parse(calls.find(c => c.url?.endsWith('/reject'))!.data)).toEqual({ rejection_reason: 'Dopunite profil' })
})

it('handles conflict and retrieves the other decision', async () => {
  mount()
  const button = await screen.findByText('Odobri')
  const adapter = api.defaults.adapter
  api.defaults.adapter = async config => {
    api.defaults.adapter = adapter
    items = [approved]
    throw new AxiosError('', undefined, config, undefined, reply(config,
      { error: { message: 'Već obrađeno' } }, 409))
  }
  fireEvent.click(button)
  await screen.findByText('Već obrađeno')
  await screen.findByText('Mila Ivić · AUTHOR')
})

it('connects privately, refreshes on notification and reconnect, and cleans up', async () => {
  items = []
  const view = mount()
  await screen.findByText('Nema zahtjeva.')
  expect(io).toHaveBeenCalledWith(expect.stringMatching(/\/admin$/),
    expect.objectContaining({ auth: { token: 'test-token' } }))
  expect(io).toHaveBeenCalledOnce()
  expect(socket.on).toHaveBeenCalledTimes(4)
  act(() => socket.events.get('connect')!())
  await screen.findByText(/WebSocket · Povezano/)
  items = [pending]
  act(() => socket.events.get('role_request_created')!())
  await screen.findByText('Odobri')
  act(() => socket.events.get('disconnect')!())
  screen.getByText('Poveži ponovo')
  items = [approved]
  act(() => socket.events.get('connect')!())
  await screen.findByText('Mila Ivić · AUTHOR')
  expect(calls.filter(c => c.url === '/admin/users')).toHaveLength(3)
  view.unmount()
  expect(socket.events.size).toBe(0)
  expect(socket.disconnect).toHaveBeenCalledOnce()
})

it('keeps REST filters working offline, retries and closes on logout', async () => {
  mount()
  await screen.findByText('Odobri')
  act(() => socket.events.get('connect_error')!())
  fireEvent.change(screen.getByRole('combobox'), { target: { value: 'REJECTED' } })
  await screen.findByText('Nema zahtjeva.')
  expect(calls.at(-1)?.params).toEqual({ status: 'REJECTED' })
  fireEvent.click(screen.getByText('Poveži ponovo'))
  expect(socket.connect).toHaveBeenCalledTimes(2)
  act(() => clearToken())
  await screen.findByText('Prijava')
  expect(socket.events.size).toBe(0)
  expect(socket.disconnect).toHaveBeenCalledTimes(2)
})

it('ignores a delayed response for a previous filter', async () => {
  mount()
  await screen.findByText('Odobri')
  let finish!: () => void
  const adapter = api.defaults.adapter
  api.defaults.adapter = config => new Promise(resolve => {
    finish = () => resolve(reply(config, { role_requests: [pending] }))
  })
  fireEvent.change(screen.getByRole('combobox'), { target: { value: 'PENDING' } })
  await waitFor(() => expect(finish).toBeDefined())
  api.defaults.adapter = adapter
  fireEvent.change(screen.getByRole('combobox'), { target: { value: 'APPROVED' } })
  await screen.findByText('Nema zahtjeva.')
  await act(async () => finish())
  expect(screen.queryByText('Odobri')).toBeNull()
})

it('isolates late REST results and socket callbacks across sessions', async () => {
  const adapter = api.defaults.adapter
  let finish!: () => void
  api.defaults.adapter = config => new Promise(resolve => {
    if (config.url === '/admin/role-requests') {
      finish = () => resolve(reply(config, { role_requests: [pending] }))
    } else resolve(reply(config, { users: [admin] }))
  })
  mount()
  await waitFor(() => expect(finish).toBeDefined())
  const notify = socket.events.get('role_request_created')!
  items = []
  api.defaults.adapter = adapter
  act(() => setToken('replacement'))
  await screen.findByText('Nema zahtjeva.')
  expect(socket.disconnect).toHaveBeenCalledOnce()
  expect(io).toHaveBeenLastCalledWith(expect.stringMatching(/\/admin$/),
    expect.objectContaining({ auth: { token: 'replacement' } }))
  await act(async () => { notify(); finish() })
  expect(calls).toHaveLength(2)
  expect(screen.queryByText('Odobri')).toBeNull()
})
