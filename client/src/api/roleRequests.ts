import api from './client'
import type { RoleRequest } from '../types/roleRequest'
import type { ApiError } from '../types/auth'

function invalid(): never {
  throw { code: 'INVALID_RESPONSE', status: null, message: 'Neispravan odgovor servera.' } satisfies ApiError
}

function date(value: unknown) {
  return typeof value === 'string' && Number.isFinite(Date.parse(value))
}

function validate(item: RoleRequest, userId: number) {
  if (!item || !Number.isSafeInteger(item.id) || item.id <= 0 || item.user_id !== userId ||
      !['PENDING', 'APPROVED', 'REJECTED'].includes(item.status) || !date(item.created_at) ||
      (item.status === 'PENDING' ? item.reviewed_at !== null : !date(item.reviewed_at)) ||
      (item.status === 'REJECTED'
        ? typeof item.rejection_reason !== 'string' || !item.rejection_reason.trim()
        : item.rejection_reason !== null)) invalid()
  return item
}

export async function getRoleRequests(userId: number) {
  const { data, status } = await api.get<{ role_requests: RoleRequest[] }>('/role-requests/me')
  if (status !== 200 || !Array.isArray(data?.role_requests)) invalid()
  return data.role_requests.map(item => validate(item, userId))
}

export async function submitRoleRequest(userId: number) {
  const { data, status } = await api.post<{ role_request: RoleRequest; message: string }>('/role-requests', {})
  if (status !== 201 || typeof data?.message !== 'string' || !data.message.trim() ||
      validate(data.role_request, userId).status !== 'PENDING') invalid()
  return data
}
