import { createContext } from 'react'
import type { AuthState } from '../types/auth'

export const AuthContext = createContext<(AuthState & {
  retry?: () => void
  clearSession: () => void
}) | null>(null)
