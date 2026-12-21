import api from './client'
import { validTrailId } from './trails'

import type { ApiError } from '../types/auth'
import type { FavoriteStatus } from '../types/favorite'


function invalid(): never {
  throw {
    code: 'INVALID_RESPONSE',
    status: null,
    message: 'Neispravan odgovor servera.',
  } satisfies ApiError
}


function isRecord(
  value: unknown
): value is Record<string, unknown> {
  return (
    typeof value === 'object' &&
    value !== null &&
    !Array.isArray(value)
  )
}


function validateStatus(
  value: unknown,
  trailId: number
): FavoriteStatus {
  if (
    !isRecord(value) ||
    value.trail_id !== trailId ||
    typeof value.is_favorite !== 'boolean'
  ) {
    invalid()
  }

  return {
    trail_id: trailId,
    is_favorite: value.is_favorite,
  }
}


export async function getFavoriteStatus(
  trailId: number
): Promise<FavoriteStatus> {
  if (!validTrailId(trailId)) {
    invalid()
  }

  const { data, status } = await api.get<unknown>(
    `/trails/${trailId}/favorite`
  )

  if (status !== 200) {
    invalid()
  }

  return validateStatus(data, trailId)
}


export async function addFavorite(
  trailId: number
): Promise<FavoriteStatus> {
  if (!validTrailId(trailId)) {
    invalid()
  }

  const { data, status } = await api.post<unknown>(
    `/trails/${trailId}/favorite`,
    {}
  )

  if (status !== 200 && status !== 201) {
    invalid()
  }

  const result = validateStatus(data, trailId)

  if (!result.is_favorite) {
    invalid()
  }

  return result
}


export async function removeFavorite(
  trailId: number
): Promise<void> {
  if (!validTrailId(trailId)) {
    invalid()
  }

  const { status } = await api.delete(
    `/trails/${trailId}/favorite`
  )

  if (status !== 204) {
    invalid()
  }
}