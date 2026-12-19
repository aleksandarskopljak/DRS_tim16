import * as authApi from '../api/auth'
import { returnPath } from '../utils/returnPath'
import { useCallback, useEffect, useRef, useState, useSyncExternalStore, type PropsWithChildren } from 'react'
import { clearToken, setToken, getToken, subscribe, tokenRevision } from '../services/token'
import type { AuthState, LoginRequest, CurrentUserResponse } from '../types/auth'
import { AuthContext } from './AuthContext'

type Props = PropsWithChildren<{ verify?: () => Promise<CurrentUserResponse> }>

export function AuthProvider({ verify, children }: Props) {
  const revision = useSyncExternalStore(subscribe, tokenRevision)
  const token = getToken()
  const [attempt, retry] = useState(0)
  const [checked, setChecked] = useState<{
    revision: number; attempt: number; state: AuthState
  } | null>(null)

  const operation = useRef(0)
  const verified = checked?.revision === revision && checked.attempt === attempt

  useEffect(() => () => { operation.current++ }, [])

  function clearSession() {
    operation.current++
    clearToken()
  }

  async function login(input: LoginRequest, from?: unknown) {
    const id = ++operation.current
    const start = tokenRevision()
    const result = await authApi.login(input)
    if (id !== operation.current || start !== tokenRevision()) {
      throw { status: null, code: 'SUPERSEDED', message: 'Sesija je promijenjena.' }
    }
    setToken(result.access_token)
    setChecked({ revision: tokenRevision(), attempt, state: { status: 'authenticated', user: result.user } })
    return returnPath(from)
  }

  async function logout() {
    ++operation.current
    const start = tokenRevision()
    const result = await authApi.logout().catch((error: unknown) => {
      if (error && typeof error === 'object' && 'status' in error && error.status === 401) throw error
      throw { ...(typeof error === 'object' ? error : {}), message: 'Serverski opoziv nije potvrđen. Ponovite odjavu ili očistite samo lokalnu sesiju.' }
    })
    if (start === tokenRevision()) clearToken()
    return result
  }

  useEffect(() => {
    if (!token || !verify || verified) return
    let active = true
    async function check(current: string, request: NonNullable<Props['verify']>) {
      let state: AuthState
      try {
        const { user } = await request()
        if (!user || !Number.isInteger(user.id) || !['HIKER', 'AUTHOR', 'ADMIN'].includes(user.role)) {
          throw new Error('Neispravan odgovor')
        }
        state = { status: 'authenticated', user }
      } catch {
        // The API interceptor clears a rejected token. Keep it on temporary failures.
        state = { status: 'unavailable', user: null }
      }
      if (active && current === getToken()) setChecked({ revision, attempt, state })
    }
    void check(token, verify)
    return () => { active = false }
  }, [token, verify, attempt, revision, verified])

  let state: AuthState = { status: 'unauthenticated', user: null }
  if (token) {
    state = verified
      ? checked.state
      : { status: verify ? 'initializing' : 'unavailable', user: null }
  }
  const userId = state.user?.id
  const verifyAuthor = useCallback(async () => {
    if (!userId || revision !== tokenRevision()) return
    const { user } = await authApi.getCurrentUser()
    if (revision !== tokenRevision()) return
    if (user.id !== userId || user.role !== 'AUTHOR') {
      throw new Error('Uloga autora još nije potvrđena. Osvježite status.')
    }
    setChecked(current => {
      if (current?.revision !== revision || current.state.user?.id !== userId) return current
      return { ...current, state: { status: 'authenticated', user: { ...current.state.user, role: user.role } } }
    })
  }, [revision, userId])

  return <AuthContext.Provider value={{
    verifyAuthor,
    ...state, retry: verify ? () => retry(n => n + 1) : undefined, clearSession,
    login, logout, register: authApi.register,
    refreshUser: ({ id, first_name, last_name, email, profile_image }) => {
      if (revision !== tokenRevision()) return
      setChecked(current => {
        if (current?.revision !== revision || current.state.user?.id !== id) return current
        const user = { ...current.state.user, first_name, last_name, email, profile_image }
        return { ...current, state: { status: 'authenticated', user } }
      })
    },
  }}>{children}</AuthContext.Provider>
}
