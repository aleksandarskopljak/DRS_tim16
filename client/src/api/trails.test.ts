import { afterEach, expect, it } from 'vitest'
import { AxiosError, AxiosHeaders, type InternalAxiosRequestConfig } from 'axios'
import api from './client'
import {
  createTrail, deleteTrail, getTrail, getTrailImage, listMyTrails, listTrails, updateTrail, uploadTrailImage,
} from './trails'
import { clearToken, setToken } from '../services/token'
import type { Trail, TrailInput } from '../types/trail'

const original = api.defaults.adapter

const input: TrailInput = {
  name: 'Rtanj', mountain_range: 'Karpati', trail_type: 'SUMMIT', difficulty: 'MEDIUM',
  length_km: 12.35, elevation_gain_m: 900, estimated_duration_minutes: 240, highest_point_m: 1565,
  highest_point_lat: 43.776, highest_point_lng: 21.893, recommended_season: 'SUMMER',
  recommended_time_of_day: 'MORNING', max_group_size: 12, equipment: 'Cipele', route_description: 'Opis',
  is_marked: true, has_water_source: false, has_mountain_hut: false, kid_friendly: false, pet_friendly: false,
}
const trail: Trail = { ...input, id: 7, image: null, author: { id: 3, first_name: 'Ana', last_name: 'Ivić' },
  created_at: '2026-12-20T10:00:00Z', updated_at: '2026-12-20T10:00:00Z' }

function reply(config: InternalAxiosRequestConfig, data: unknown, status = 200) {
  return { config, data, status, statusText: '', headers: new AxiosHeaders() }
}

afterEach(() => {
  api.defaults.adapter = original
  clearToken()
})

it('lists trails with the bearer token', async () => {
  setToken('trail-token')
  api.defaults.adapter = async config => {
    expect(config.method).toBe('get')
    expect(config.url).toBe('/trails')
    expect(config.headers.get('Authorization')).toBe('Bearer trail-token')
    return reply(config, { trails: [trail] })
  }
  expect(await listTrails()).toEqual([trail])
})

it('rejects own trails that belong to someone else', async () => {
  api.defaults.adapter = async config => {
    expect(config.url).toBe('/trails/me')
    return reply(config, { trails: [trail] })
  }
  await expect(listMyTrails(4)).rejects.toMatchObject({ code: 'INVALID_RESPONSE' })
  expect(await listMyTrails(3)).toHaveLength(1)
})

it('validates trail details', async () => {
  for (const bad of [{ ...trail, id: 8 }, { ...trail, difficulty: 'EXTREME' }, { ...trail, length_km: 0 },
    { ...trail, image: '/elsewhere' }, { ...trail, kid_friendly: 'yes' }, { ...trail, author: null }]) {
    api.defaults.adapter = async config => reply(config, { trail: bad })
    await expect(getTrail(7)).rejects.toMatchObject({ code: 'INVALID_RESPONSE' })
  }
  api.defaults.adapter = async config => {
    expect(config.url).toBe('/trails/7')
    return reply(config, { trail })
  }
  expect(await getTrail(7)).toEqual(trail)
  await expect(getTrail(2 ** 31)).rejects.toMatchObject({ code: 'INVALID_RESPONSE' })
})

it('sends only known fields on create and update', async () => {
  api.defaults.adapter = async config => {
    const body = JSON.parse(config.data)
    if (config.method === 'post') {
      expect(config.url).toBe('/trails')
      expect(body).toEqual(input)
      return reply(config, { message: 'Kreirano', trail }, 201)
    }
    expect(config.method).toBe('patch')
    expect(config.url).toBe('/trails/7')
    expect(body).toEqual({ name: 'Novo' })
    return reply(config, { message: 'Ažurirano', trail: { ...trail, name: 'Novo' } })
  }
  const extra = { ...input, author_id: 9 } as TrailInput
  expect((await createTrail(extra)).trail.id).toBe(7)
  expect((await updateTrail(7, { name: 'Novo', author_id: 9 } as Partial<TrailInput>)).trail.name).toBe('Novo')
  await expect(updateTrail(7, {})).rejects.toMatchObject({ code: 'INVALID_RESPONSE' })
})

it('requires 201 for creation and 204 for deletion', async () => {
  api.defaults.adapter = async config => config.method === 'delete'
    ? reply(config, '', 204) : reply(config, { message: 'Kreirano', trail })
  await expect(createTrail(input)).rejects.toMatchObject({ code: 'INVALID_RESPONSE' })
  await expect(deleteTrail(7)).resolves.toBeUndefined()
})

it('uploads the image as multipart without the JSON content type', async () => {
  const file = new File([new Uint8Array([137, 80, 78, 71])], 'staza.png', { type: 'image/png' })
  api.defaults.adapter = async config => {
    expect(config.url).toBe('/trails/7/image')
    expect(config.data).toBeInstanceOf(FormData)
    expect((config.data as FormData).get('image')).toBeInstanceOf(File)
    expect(String(config.headers.get('Content-Type') ?? '')).not.toContain('application/json')
    return reply(config, { message: 'Sačuvano', trail: { ...trail, image: '/api/trails/7/image' } })
  }
  expect((await uploadTrailImage(7, file)).trail.image).toBe('/api/trails/7/image')
  await expect(uploadTrailImage(7, new File(['GIF'], 'a.gif', { type: 'image/gif' })))
    .rejects.toMatchObject({ code: 'INVALID_RESPONSE' })
})

it('downloads the image as a blob', async () => {
  api.defaults.adapter = async config => {
    expect(config.responseType).toBe('blob')
    return reply(config, new Blob(['png'], { type: 'image/png' }))
  }
  expect((await getTrailImage(7)).type).toBe('image/png')
})

it('passes field errors through', async () => {
  api.defaults.adapter = async config => {
    throw new AxiosError('', undefined, config, undefined, reply(config,
      { error: { code: 'VALIDATION_ERROR', message: 'Podaci nisu ispravni.', fields: { name: 'Obavezno.' } } }, 400))
  }
  await expect(createTrail(input)).rejects.toMatchObject({ status: 400, fields: { name: 'Obavezno.' } })
})
