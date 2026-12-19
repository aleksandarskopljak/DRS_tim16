import api from './client'
import type { AdminUser, AdminRequest, Filter } from '../types/admin'

function invalid(): never {
  throw new Error('Neispravan odgovor servera.')
}

function id(value: number) {
  return Number.isSafeInteger(value) && value > 0
}

function date(value: unknown) {
  return typeof value === 'string' && Number.isFinite(Date.parse(value))
}

function person(user: AdminRequest['user']) {
  return user && id(user.id) && ['ADMIN', 'AUTHOR', 'HIKER'].includes(user.role) &&
    [user.first_name, user.last_name, user.email].every(v => typeof v === 'string' && v.trim())
}

function valid(item: AdminRequest) {
  return item && id(item.id) && person(item.user) && item.user_id === item.user.id &&
    date(item.created_at) && ['PENDING', 'APPROVED', 'REJECTED'].includes(item.status) &&
    (item.status === 'PENDING' ? item.reviewed_at === null : date(item.reviewed_at)) &&
    (item.status === 'REJECTED' ? typeof item.rejection_reason === 'string' && item.rejection_reason.trim()
      : item.rejection_reason === null)
}

export async function listUsers() {
  const { data, status } = await api.get<{ users: AdminUser[] }>('/admin/users')
  if (status !== 200 || !Array.isArray(data?.users) ||
      !data.users.every(user => person(user) && date(user.created_at))) invalid()
  return data.users
}

export async function listRequests(filter: Filter) {
  const { data, status } = await api.get<{ role_requests: AdminRequest[] }>('/admin/role-requests',
    { params: filter ? { status: filter } : undefined })
  if (status !== 200 || !Array.isArray(data?.role_requests) ||
      !data.role_requests.every(item => valid(item) && (!filter || item.status === filter))) invalid()
  return data.role_requests
}

export async function deleteUser(user: AdminUser) {
  if (!id(user.id) || user.role === 'ADMIN') throw new Error('Brisanje nije dozvoljeno.')
  const { status } = await api.delete('/admin/users/' + user.id)
  if (status !== 204) invalid()
}

export async function review(item: AdminRequest, reason?: string) {
  if (!id(item.id) || item.status !== 'PENDING' || item.user.role !== 'HIKER') invalid()
  const reject = reason !== undefined
  const trimmed = reason?.trim()
  if (reject && (!trimmed || trimmed.includes('\0') || [...trimmed].length > 1000))
    throw new Error('Unesite razlog odbijanja od 1 do 1000 znakova.')
  const { data, status } = await api.post<{ role_request: AdminRequest }>(
    '/admin/role-requests/' + item.id + (reject ? '/reject' : '/approve'),
    reject ? { rejection_reason: trimmed } : {})
  const result = data?.role_request
  if (status !== 200 || !valid(result) || result.id !== item.id || result.user_id !== item.user_id ||
      result.status !== (reject ? 'REJECTED' : 'APPROVED')) invalid()
}
