import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, useLocation } from 'react-router-dom'
import App from '../App'
import { validate } from '../utils/validate'

const auth = vi.hoisted(() => ({
  login: vi.fn(), register: vi.fn(), logout: vi.fn(), clearSession: vi.fn(),
  status: 'unauthenticated', user: null as null | { first_name: string; last_name: string; role: string },
}))
vi.mock('../hooks/useAuth', () => ({ useAuth: () => auth }))

const password = crypto.randomUUID()
const fields = { email: 'ana@example.org', password, confirm: password, first_name: 'Ana',
  last_name: 'Ivić', date_of_birth: '2000-02-29', gender: 'FEMALE',
  country: 'Srbija', street: 'Glavna', street_number: '12A' }

beforeEach(() => {
  vi.resetAllMocks()
  auth.status = 'unauthenticated'
  auth.user = null
})
afterEach(cleanup)

function Path() {
  return <output>{useLocation().pathname}</output>
}

function open(path = '/login') {
  render(<MemoryRouter initialEntries={[path]}><App /><Path /></MemoryRouter>)
}

function fill(values: Record<string, string>) {
  for (const [name, value] of Object.entries(values)) {
    fireEvent.change(document.getElementById(name)!, { target: { value } })
  }
}

function submit() {
  fireEvent.submit(document.querySelector('form')!)
}

it('validates before login and toggles visibility', () => {
  open()
  submit()
  expect(auth.login).not.toHaveBeenCalled()
  expect(screen.getAllByRole('alert')).toHaveLength(2)
  fireEvent.click(screen.getByLabelText('Prikaži lozinku'))
  expect(screen.getByLabelText('Lozinka').getAttribute('type')).toBe('text')
  fireEvent.click(screen.getByLabelText('Sakrij lozinku'))
  expect(screen.getByLabelText('Lozinka').getAttribute('type')).toBe('password')
})

it.each(['/login', '/register'])('prevents duplicate requests at %s', path => {
  const operation = path === '/login' ? auth.login : auth.register
  operation.mockReturnValue(new Promise(() => {}))
  open(path)
  fill(path === '/login' ? { email: fields.email, password } : fields)
  submit()
  submit()
  expect(operation).toHaveBeenCalledOnce()
})

it('returns to a protected destination', async () => {
  open('/protected')
  auth.login.mockImplementation(async () => {
    auth.status = 'authenticated'
    auth.user = { first_name: 'Ana', last_name: 'Ivić', role: 'HIKER' }
    return '/protected'
  })
  fill({ email: fields.email, password })
  submit()
  expect(await screen.findByText('Zaštićena ruta')).toBeTruthy()
  expect(auth.login).toHaveBeenCalledWith({ email: fields.email, password }, '/protected')
})

it('does not redirect a newer form after an earlier registration completes', async () => {
  let finish!: () => void
  auth.register.mockReturnValue(new Promise<void>(resolve => { finish = resolve }))
  open('/register')
  fill(fields)
  submit()
  fireEvent.click(screen.getByText('Prijavite se'))
  fireEvent.click(screen.getByText('Registrujte se'))
  await act(async () => finish())
  screen.getByText('/register')
})

it.each([401, 503, null, 429])('reports login error %s without invented delay', async status => {
  open()
  auth.login.mockRejectedValue({ status, message: 'Prijava nije uspjela.' })
  fill({ email: fields.email, password })
  submit()
  expect(await screen.findByRole('alert')).toBeTruthy()
  expect(screen.queryByRole('timer')).toBeNull()
})

it('uses Retry-After and unlocks the form', async () => {
  open()
  auth.login.mockRejectedValue({ status: 429, retryAfter: 1 })
  fill({ email: fields.email, password })
  submit()
  expect((await screen.findByRole('timer')).textContent).toContain('0:01')
  submit()
  expect(auth.login).toHaveBeenCalledOnce()
  await waitFor(() => expect(screen.queryByRole('timer')).toBeNull(), { timeout: 2500 })
})

it('requires matching confirmation and sends only registration fields', async () => {
  open('/register')
  fill({ ...fields, confirm: 'different' })
  submit()
  expect(auth.register).not.toHaveBeenCalled()
  fill({ confirm: password })
  submit()
  expect(await screen.findByText('Prijava')).toBeTruthy()
  expect(auth.register.mock.calls[0][0]).not.toHaveProperty('confirm')
  expect(auth.register.mock.calls[0][0]).not.toHaveProperty('role')
})

it.each([{ code: 'EMAIL_ALREADY_EXISTS', message: 'Zauzeta' },
  { code: 'VALIDATION_ERROR', fields: { email: 'Zauzeta' }, message: 'Provjerite podatke' }])(
  'shows registration errors by field %#', async error => {
    auth.register.mockRejectedValue(error)
    open('/register')
    fill(fields)
    submit()
    expect((await screen.findByText('Zauzeta')).id).toBe('email-error')
  },
)

it.each([['email', 'a..b@example.org'], ['email', 'a@localhost'], ['date_of_birth', '2001-02-29'],
  ['date_of_birth', '3000-01-01'], ['password', 'short'], ['gender', 'invalid'], ['street_number', ' '.repeat(5)],
  ['country', 'x'.repeat(101)]])('rejects invalid %s %#', (name, value) => {
  const data = new FormData()
  Object.entries(fields).forEach(([key, field]) => data.set(key, field))
  data.set(name, value)
  expect(validate(data, true).errors[name]).toBeTruthy()
})

it.each([true, false])('allows explicit recovery after uncertain logout %#', async local => {
  auth.status = 'authenticated'
  auth.user = { first_name: 'Ana', last_name: 'Ivić', role: 'ADMIN' }
  auth.logout.mockRejectedValueOnce({ status: 503 })
  open('/')
  fireEvent.click(screen.getByText('Odjavi se'))
  expect(await screen.findByRole('alert')).toBeTruthy()
  expect(auth.clearSession).not.toHaveBeenCalled()
  fireEvent.click(screen.getByText(local ? 'Obriši samo lokalnu sesiju' : 'Ponovi odjavu'))
  expect(auth.clearSession).toHaveBeenCalledTimes(local ? 1 : 0)
  expect(auth.logout).toHaveBeenCalledTimes(local ? 1 : 2)
})
