import type { RegisterRequest } from '../types/auth'

export type Fields = RegisterRequest & { confirm: string }
export type Errors = Record<string, string>
const limits = { first_name: 100, last_name: 100, email: 255, password: 128,
  confirm: 128, date_of_birth: 10, gender: 6, country: 100, street: 150, street_number: 20 }

function emailValid(email: string) {
  const [local, domain, ...extra] = email.toLowerCase().split('@')
  const parts = domain?.split('.')
  return !extra.length && local.length <= 64 && !local.includes('..') &&
    !local.startsWith('.') && !local.endsWith('.') && /^[a-z0-9!#$%&'*+/=?^_`{|}~.-]+$/.test(local) &&
    parts?.length > 1 && /^[a-z]{2,63}$/.test(parts.pop() ?? '') &&
    parts.every(part => /^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/.test(part))
}

export function validate(data: FormData, register: boolean) {
  const errors: Errors = {}
  function read(name: keyof Fields) {
    const raw = String(data.get(name) ?? '')
    const value = name === 'password' || name === 'confirm' ? raw : raw.trim()
    if (!value.trim() || value.includes('\0')) errors[name] = 'Obavezno polje.'
    else if ([...value].length > limits[name]) errors[name] = 'Najviše ' + limits[name] + ' znakova.'
    return value
  }
  const email = read('email').toLowerCase()
  const password = read('password')
  if (!errors.email && !emailValid(email)) errors.email = 'Unesite ispravnu email adresu.'
  const credentials = { email, password }
  if (!register) return { credentials, errors }
  const gender = read('gender')
  const date = read('date_of_birth')
  const birth = new Date(date + 'T00:00:00Z')
  if (!/^\d{4}-\d\d-\d\d$/.test(date) || !birth.getUTCFullYear() ||
      birth.toISOString().slice(0, 10) !== date || date >= new Date().toISOString().slice(0, 10))
    errors.date_of_birth = 'Unesite datum u prošlosti.'
  if ([...password].length < 12) errors.password = 'Najmanje 12 znakova.'
  if (read('confirm') !== password) errors.confirm = 'Lozinke se ne podudaraju.'
  const fields = { ...credentials, date_of_birth: date, first_name: read('first_name'),
    last_name: read('last_name'), country: read('country'), street: read('street'), street_number: read('street_number') }
  if (gender !== 'MALE' && gender !== 'FEMALE' && gender !== 'OTHER') {
    errors.gender = 'Odaberite pol.'
    return { credentials, errors }
  }
  const registration: RegisterRequest = { ...fields, gender }
  return { credentials, registration, errors }
}
