import axios from 'axios'
import type { ApiError } from '../types/auth'

function record(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

export function apiError(reason: unknown): ApiError {
  const response = axios.isAxiosError<unknown>(reason) ? reason.response : undefined
  const data = response?.data
  const error = record(data) && record(data.error) ? data.error : {}
  const retry = response?.headers['retry-after']
  const result: ApiError = {
    status: response?.status ?? null,
    code: typeof error.code === 'string' ? error.code : response ? 'HTTP_ERROR' : 'NETWORK_ERROR',
    message: typeof error.message === 'string' ? error.message : 'Zahtjev nije uspio.',
  }
  if (typeof retry === 'string' && /^\d+$/.test(retry)) result.retryAfter = Number(retry)
  if (record(error.fields)) {
    result.fields = Object.fromEntries(Object.entries(error.fields).filter(
      (entry): entry is [string, string] => typeof entry[1] === 'string',
    ))
  }
  return result
}
