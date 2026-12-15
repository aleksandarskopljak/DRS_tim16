export type UserRole = 'HIKER' | 'AUTHOR' | 'ADMIN'

export interface AuthUser {
  id: number
  first_name: string
  last_name: string
  email: string
  role: UserRole
  profile_image: string | null
  created_at: string
}

export interface LoginRequest {
  email: string
  password: string
}

export interface RegisterRequest extends LoginRequest {
  first_name: string
  last_name: string
  date_of_birth: string
  gender: 'MALE' | 'FEMALE' | 'OTHER'
  country: string
  street: string
  street_number: string
}

export interface CurrentUserResponse { user: AuthUser }
export interface LogoutResponse { message: string }
export type RegisterResponse = CurrentUserResponse & LogoutResponse
export interface LoginResponse extends CurrentUserResponse {
  access_token: string
  token_type: string
}

export interface ApiError {
  status: number | null
  code: string
  message: string
  retryAfter?: number
  fields?: Record<string, string>
}

export interface ValidationError extends ApiError {
  status: 400
  code: 'VALIDATION_ERROR'
}

export type AuthState =
  | { status: 'initializing' | 'unauthenticated' | 'unavailable'; user: null }
  | { status: 'authenticated'; user: AuthUser }
