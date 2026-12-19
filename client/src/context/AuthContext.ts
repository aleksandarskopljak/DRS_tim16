import type { register, logout } from '../api/auth'
import type { LoginRequest, AuthUser } from '../types/auth'
import { createContext } from 'react'
import type { AuthState } from '../types/auth'

export const AuthContext = createContext<(AuthState & {
  login: (input: LoginRequest, from?: unknown) => Promise<string>
  register: typeof register
  logout: typeof logout
  retry?: () => void
  clearSession: () => void
  refreshUser: (user: AuthUser) => void
  verifyAuthor: () => Promise<void>
}) | null>(null)
