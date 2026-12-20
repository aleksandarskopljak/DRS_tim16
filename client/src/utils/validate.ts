import type { RegisterRequest } from '../types/auth'
import {
  difficultyLabels, seasonLabels, timeOfDayLabels, trailFlags, trailTypeLabels, type TrailInput,
} from '../types/trail'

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

function reader(data: FormData) {
  const errors: Errors = {}
  function read(name: keyof Fields) {
    const raw = String(data.get(name) ?? '')
    const value = name === 'password' || name === 'confirm' ? raw : raw.trim()
    if (!value.trim() || value.includes('\0')) errors[name] = 'Obavezno polje.'
    else if ([...value].length > limits[name]) errors[name] = 'Najviše ' + limits[name] + ' znakova.'
    return value
  }
  const email = read('email').toLowerCase()

  if (!errors.email && !emailValid(email)) errors.email = 'Unesite ispravnu email adresu.'
  return { read, errors, email }
}

export function validate(data: FormData, register: boolean) {
  const input = reader(data)
  const { read, errors, email } = input
  const password = read('password')
  const credentials = { email, password }
  if (!register) return { credentials, errors }
  if ([...password].length < 12) errors.password = 'Najmanje 12 znakova.'
  if (read('confirm') !== password) errors.confirm = 'Lozinke se ne podudaraju.'
  const { profile } = profileFields(input)
  const registration = profile && { ...profile, password }
  return { credentials, registration, errors }
}

export function validateProfile(data: FormData) {
  return profileFields(reader(data))
}

function profileFields({ read, errors, email }: ReturnType<typeof reader>) {
  const gender = read('gender')
  const date = read('date_of_birth')
  const birth = new Date(date + 'T00:00:00Z')
  if (!/^\d{4}-\d\d-\d\d$/.test(date) || !birth.getUTCFullYear() ||
      birth.toISOString().slice(0, 10) !== date || date >= new Date().toISOString().slice(0, 10))
    errors.date_of_birth = 'Unesite datum u prošlosti.'
  const fields = { email, date_of_birth: date, first_name: read('first_name'),
    last_name: read('last_name'), country: read('country'), street: read('street'), street_number: read('street_number') }
  if (gender !== 'MALE' && gender !== 'FEMALE' && gender !== 'OTHER') {
    errors.gender = 'Odaberite pol.'
    return { errors }
  }
  const profile: Omit<RegisterRequest, 'password'> = { ...fields, gender }
  return { profile, errors }
}

const trailTexts = { name: 150, mountain_range: 150, equipment: 2000, route_description: 10000 }
const trailChoices = {
  trail_type: trailTypeLabels, difficulty: difficultyLabels,
  recommended_season: seasonLabels, recommended_time_of_day: timeOfDayLabels,
}
// field: [minimum, maximum]
const trailIntegers = { elevation_gain_m: [0, 9000], highest_point_m: [-500, 9000],
  estimated_duration_minutes: [1, 10080], max_group_size: [1, 1000] }
// field: [minimum, maximum, decimal places, minimum is exclusive]
const trailDecimals = { length_km: [0, 9999.99, 2, true], highest_point_lat: [-90, 90, 6, false],
  highest_point_lng: [-180, 180, 6, false] } as const

export function validateTrail(data: FormData) {
  const errors: Errors = {}
  const values: Record<string, unknown> = {}
  const raw = (name: string) => String(data.get(name) ?? '').trim()

  for (const [name, limit] of Object.entries(trailTexts)) {
    const value = raw(name)
    if (!value || value.includes('\0')) errors[name] = 'Obavezno polje.'
    else if ([...value].length > limit) errors[name] = 'Najviše ' + limit + ' znakova.'
    values[name] = value
  }
  for (const [name, labels] of Object.entries(trailChoices)) {
    const value = raw(name)
    if (!Object.hasOwn(labels, value)) errors[name] = 'Odaberite vrijednost.'
    values[name] = value
  }
  for (const [name, [min, max]] of Object.entries(trailIntegers)) {
    const value = raw(name)
    if (!value) errors[name] = 'Obavezno polje.'
    else if (!/^-?\d+$/.test(value)) errors[name] = 'Unesite cijeli broj.'
    else if (Number(value) < min || Number(value) > max) errors[name] = `Dozvoljeno od ${min} do ${max}.`
    values[name] = Number(value)
  }
  for (const [name, [min, max, places, exclusive]] of Object.entries(trailDecimals)) {
    const value = raw(name).replace(',', '.')
    const number = Number(value)
    if (!value) errors[name] = 'Obavezno polje.'
    else if (!/^-?\d+(\.\d+)?$/.test(value)) errors[name] = 'Unesite broj.'
    else if ((value.split('.')[1] ?? '').length > places) errors[name] = 'Najviše ' + places + ' decimala.'
    else if ((exclusive ? number <= min : number < min) || number > max)
      errors[name] = `Dozvoljeno ${exclusive ? 'veće od' : 'od'} ${min} do ${max}.`
    values[name] = number
  }
  for (const flag of trailFlags) values[flag] = data.get(flag) === 'on'

  return Object.keys(errors).length ? { errors } : { trail: values as unknown as TrailInput, errors }
}
