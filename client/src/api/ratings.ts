import api from './client'
import { validTrailId } from './trails'

import type { ApiError } from '../types/auth'
import type {
  RatingValue,
  RatingSummary,
  RatingInput,
} from '../types/rating'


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


function isRatingValue(
  value: unknown
): value is RatingValue {
  return (
    value === 1 ||
    value === 2 ||
    value === 3 ||
    value === 4 ||
    value === 5
  )
}


function validateSummary(
  value: unknown,
  trailId: number
): RatingSummary {
  if (!isRecord(value)) {
    invalid()
  }

  const {
    trail_id,
    average_rating,
    rating_count,
    my_rating,
  } = value

  if (
    trail_id !== trailId ||
    typeof rating_count !== 'number' ||
    !Number.isSafeInteger(rating_count) ||
    rating_count < 0
  ) {
    invalid()
  }

  if (
    average_rating !== null &&
    (
      typeof average_rating !== 'number' ||
      !Number.isFinite(average_rating) ||
      average_rating < 1 ||
      average_rating > 5
    )
  ) {
    invalid()
  }

  if (
    my_rating !== null &&
    !isRatingValue(my_rating)
  ) {
    invalid()
  }

  if (
    rating_count === 0 &&
    (
      average_rating !== null ||
      my_rating !== null
    )
  ) {
    invalid()
  }

  if (
    rating_count > 0 &&
    average_rating === null
  ) {
    invalid()
  }

  return {
    trail_id: trailId,
    average_rating,
    rating_count,
    my_rating,
  }
}


export async function getTrailRatings(
  trailId: number
): Promise<RatingSummary> {
  if (!validTrailId(trailId)) {
    invalid()
  }

  const { data, status } = await api.get<unknown>(
    `/trails/${trailId}/ratings`
  )

  if (status !== 200) {
    invalid()
  }

  return validateSummary(data, trailId)
}


export async function createRating(
  trailId: number,
  input: RatingInput
): Promise<RatingSummary> {
  if (
    !validTrailId(trailId) ||
    !isRatingValue(input.rating)
  ) {
    invalid()
  }

  const { data, status } = await api.post<unknown>(
    `/trails/${trailId}/ratings`,
    { rating: input.rating }
  )

  if (status !== 201) {
    invalid()
  }

  const summary = validateSummary(data, trailId)

  if (summary.my_rating !== input.rating) {
    invalid()
  }

  return summary
}


export async function updateRating(
  trailId: number,
  input: RatingInput
): Promise<RatingSummary> {
  if (
    !validTrailId(trailId) ||
    !isRatingValue(input.rating)
  ) {
    invalid()
  }

  const { data, status } = await api.patch<unknown>(
    `/trails/${trailId}/ratings/me`,
    { rating: input.rating }
  )

  if (status !== 200) {
    invalid()
  }

  const summary = validateSummary(data, trailId)

  if (summary.my_rating !== input.rating) {
    invalid()
  }

  return summary
}