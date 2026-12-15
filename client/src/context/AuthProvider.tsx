import { useEffect, useState, useSyncExternalStore, type PropsWithChildren } from 'react'
import { clearToken, getToken, subscribe, tokenRevision } from '../services/token'
import type { AuthState, CurrentUserResponse } from '../types/auth'
import { AuthContext } from './AuthContext'

type Props = PropsWithChildren<{ verify?: () => Promise<CurrentUserResponse> }>

export function AuthProvider({ verify, children }: Props) {
  const revision = useSyncExternalStore(subscribe, tokenRevision)
  const token = getToken()
  const [attempt, retry] = useState(0)
  const [checked, setChecked] = useState<{
    revision: number; attempt: number; state: AuthState
  } | null>(null)

  useEffect(() => {
    if (!token || !verify) return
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
  }, [token, verify, attempt, revision])

  let state: AuthState = { status: 'unauthenticated', user: null }
  if (token) {
    state = verify && checked?.revision === revision && checked.attempt === attempt
      ? checked.state
      : { status: verify ? 'initializing' : 'unavailable', user: null }
  }
  return <AuthContext.Provider value={{
    ...state, retry: verify ? () => retry(n => n + 1) : undefined, clearSession: clearToken,
  }}>{children}</AuthContext.Provider>
}
