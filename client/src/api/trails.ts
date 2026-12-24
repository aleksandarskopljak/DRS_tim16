import api from './client'
import { validImage } from './profile'
import type { ApiError } from '../types/auth'
import {
  difficultyLabels, seasonLabels, timeOfDayLabels, trailFlags, trailTypeLabels,
  type Trail, type TrailField, type TrailInput, type TrailMutationResponse,
  type TrailSummary, type TrailUpdate,
} from '../types/trail'

const MAX_ID = 2 ** 31 - 1

export const trailFields: readonly TrailField[] = [
  'name', 'mountain_range', 'trail_type', 'difficulty', 'length_km', 'elevation_gain_m',
  'estimated_duration_minutes', 'highest_point_m', 'highest_point_lat', 'highest_point_lng',
  'recommended_season', 'recommended_time_of_day', 'max_group_size', 'equipment',
  'route_description', ...trailFlags,
]

function invalid(): never {
  throw { code: 'INVALID_RESPONSE', status: null, message: 'Neispravan odgovor servera.' } satisfies ApiError
}

function record(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function integer(value: unknown, min: number, max: number) {
  return Number.isSafeInteger(value) && (value as number) >= min && (value as number) <= max
}

function number(value: unknown, min: number, max: number) {
  return typeof value === 'number' && Number.isFinite(value) && value >= min && value <= max
}

function text(value: unknown, max: number) {
  return typeof value === 'string' && !!value.trim() && [...value].length <= max
}

function date(value: unknown) {
  return typeof value === 'string' && Number.isFinite(Date.parse(value))
}

function oneOf(value: unknown, labels: Record<string, string>) {
  return typeof value === 'string' && Object.hasOwn(labels, value)
}

export function validTrailId(id: number) {
  return integer(id, 1, MAX_ID)
}

function summary(value: unknown): TrailSummary {
  if (!record(value)) invalid()
  const trail = value as unknown as TrailSummary
  const author: unknown = trail.author
  if (!validTrailId(trail.id) || !text(trail.name, 150) || !text(trail.mountain_range, 150) ||
      !oneOf(trail.trail_type, trailTypeLabels) || !oneOf(trail.difficulty, difficultyLabels) ||
      !number(trail.length_km, 0, 9999.99) || trail.length_km <= 0 ||
      !integer(trail.elevation_gain_m, 0, 9000) || !integer(trail.estimated_duration_minutes, 1, 10080) ||
      (trail.image !== null && trail.image !== `/api/trails/${trail.id}/image`) ||
      !record(author) || !integer(author.id, 1, Number.MAX_SAFE_INTEGER) ||
      typeof author.first_name !== 'string' || typeof author.last_name !== 'string' ||
      !date(trail.created_at)) invalid()
  return trail
}

function detail(value: unknown): Trail {
  const trail = summary(value) as Trail
  if (!integer(trail.highest_point_m, -500, 9000) || !number(trail.highest_point_lat, -90, 90) ||
      !number(trail.highest_point_lng, -180, 180) || !oneOf(trail.recommended_season, seasonLabels) ||
      !oneOf(trail.recommended_time_of_day, timeOfDayLabels) || !integer(trail.max_group_size, 1, 1000) ||
      !text(trail.equipment, 2000) || !text(trail.route_description, 10000) ||
      !trailFlags.every(flag => typeof trail[flag] === 'boolean') || !date(trail.updated_at)) invalid()
  return trail
}

function list(data: unknown, status: number) {
  if (status !== 200 || !record(data) || !Array.isArray(data.trails)) invalid()
  return data.trails.map(summary)
}

function mutation(data: unknown, status: number, expected: number, id?: number): TrailMutationResponse {
  if (status !== expected || !record(data) || !text(data.message, Infinity)) invalid()
  const trail = detail(data.trail)
  if (id !== undefined && trail.id !== id) invalid()
  return { message: data.message as string, trail }
}

// Only known fields are sent: the server rejects anything else, author_id included.
function pick(input: TrailUpdate) {
  return Object.fromEntries(trailFields.filter(field => input[field] !== undefined)
    .map(field => [field, input[field]]))
}

export async function listTrails() {
  const { data, status } = await api.get<unknown>('/trails')
  return list(data, status)
}

export async function listMyTrails(authorId: number) {
  const { data, status } = await api.get<unknown>('/trails/me')
  const trails = list(data, status)
  if (trails.some(trail => trail.author.id !== authorId)) invalid()
  return trails
}

export async function listFavoriteTrails() {
  const { data, status } = await api.get<unknown>('/users/me/favorites')
  return list(data, status)
}

export async function getTrail(id: number) {
  if (!validTrailId(id)) invalid()
  const { data, status } = await api.get<unknown>(`/trails/${id}`)
  if (status !== 200 || !record(data)) invalid()
  const trail = detail(data.trail)
  if (trail.id !== id) invalid()
  return trail
}

export async function createTrail(input: TrailInput) {
  const { data, status } = await api.post<unknown>('/trails', pick(input))
  return mutation(data, status, 201)
}

export async function updateTrail(id: number, changes: TrailUpdate) {
  const body = pick(changes)
  if (!validTrailId(id) || !Object.keys(body).length) invalid()
  const { data, status } = await api.patch<unknown>(`/trails/${id}`, body)
  return mutation(data, status, 200, id)
}

export async function deleteTrail(id: number) {
  if (!validTrailId(id)) invalid()
  const { status } = await api.delete(`/trails/${id}`)
  if (status !== 204) invalid()
}

export async function uploadTrailImage(id: number, file: File) {
  if (!validTrailId(id) || !validImage(file)) invalid()
  const form = new FormData()
  form.append('image', file)
  const { data, status } = await api.post<unknown>(
    `/trails/${id}/image`, form, { headers: { 'Content-Type': undefined } }
  )
  const result = mutation(data, status, 200, id)
  if (!result.trail.image) invalid()
  return result
}

export async function getTrailImage(id: number) {
  if (!validTrailId(id)) invalid()
  const { data, status } = await api.get<Blob>(`/trails/${id}/image`, { responseType: 'blob' })
  if (status !== 200 || !(data instanceof Blob) || !validImage(data)) invalid()
  return data
}
export async function getTrailWeather(id: number, signal: AbortSignal) {
  if (!validTrailId(id)) invalid()
  const { data, status } = await api.get<unknown>(`/trails/${id}/weather`, { signal })
  if (status !== 200 || !record(data) || !record(data.weather)) invalid()
  const { timezone, stale, current, days } = data.weather
  if (typeof timezone !== 'string' || !timezone || typeof stale !== 'boolean'
      || !record(current) || typeof current.time !== 'string'
      || !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}/.test(current.time)
      || !Array.isArray(days) || days.length !== 3) invalid()

  function metric(value: unknown, min = -Infinity) {
    if (typeof value !== 'number' || !Number.isFinite(value) || value < min) invalid()
    return value
  }

  return {
    timezone, stale, time: current.time,
    temperature: metric(current.temperature_c),
    wind: metric(current.wind_kmh, 0),
    precipitation: metric(current.precipitation_mm, 0),
    visibility: metric(current.visibility_m, 0),
    days: days.map((item: unknown) => {
      if (!record(item) || typeof item.day !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(item.day)) invalid()
      const low = metric(item.low_c)
      return {
        date: item.day, low, high: metric(item.high_c, low),
        wind: metric(item.max_wind_kmh, 0),
        precipitation: metric(item.precipitation_mm, 0),
      }
    }),
  }
}
