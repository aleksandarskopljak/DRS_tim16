import api from './client'
import type {
  ApiError, AuthUser, CurrentUserResponse, LoginRequest, LoginResponse,
  LogoutResponse, RegisterRequest, RegisterResponse,
} from '../types/auth'

function invalid(): never {
  throw { code: 'INVALID_RESPONSE', status: null, message: 'Neispravan odgovor servera.' } satisfies ApiError
}

function user(value: AuthUser): AuthUser {
  if (!value || !Number.isSafeInteger(value.id) || value.id <= 0 ||
      !['HIKER', 'AUTHOR', 'ADMIN'].includes(value.role) ||
      ![value.first_name, value.last_name, value.email, value.created_at]
        .every(field => typeof field === 'string' && field.trim()) ||
      !Number.isFinite(Date.parse(value.created_at)) ||
      !(value.profile_image === null || typeof value.profile_image === 'string')) invalid()
  return value
}

export async function register(input: RegisterRequest): Promise<RegisterResponse> {
  const { first_name, last_name, email, password, date_of_birth, gender, country, street, street_number } = input
  const { data, status } = await api.post<RegisterResponse>('/auth/register', {
    first_name, last_name, email, password, date_of_birth, gender, country, street, street_number,
  })
  if (status !== 201 || typeof data?.message !== 'string' || user(data.user).role !== 'HIKER') invalid()
  return data
}

export async function login({ email, password }: LoginRequest): Promise<LoginResponse> {
  const { data, status } = await api.post<LoginResponse>('/auth/login', { email, password })
  if (status !== 200 || data?.token_type !== 'Bearer' || typeof data.access_token !== 'string' ||
      !/^[\w-]+\.[\w-]+\.[\w-]+$/.test(data.access_token)) invalid()
  user(data.user)
  return data
}

export async function getCurrentUser(): Promise<CurrentUserResponse> {
  const { data, status } = await api.get<CurrentUserResponse>('/auth/me')
  if (status !== 200 || !data) invalid()
  return { user: user(data.user) }
}

export async function logout(): Promise<LogoutResponse> {
  const { data, status } = await api.post<LogoutResponse>('/auth/logout')
  if (status !== 200 || typeof data?.message !== 'string' || !data.message.trim()) invalid()
  return data
}
