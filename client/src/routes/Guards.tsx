import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { useAuth } from '../hooks/useAuth'
import type { UserRole } from '../types/auth'
import { returnPath } from '../utils/returnPath'

export function ProtectedRoute({ roles }: { roles?: readonly UserRole[] }) {
  const auth = useAuth()
  const from = returnPath(useLocation().pathname)
  switch (auth.status) {
    case 'initializing':
      return <p role="status">Provjera sesije…</p>
    case 'unavailable':
      return <section role="alert">Provjera sesije nije dostupna. {auth.retry && <button onClick={auth.retry}>Pokušaj ponovo</button>}</section>
    case 'unauthenticated':
      return <Navigate replace to="/login" state={{ from }} />
    case 'authenticated':
      return roles && !roles.includes(auth.user.role)
        ? <Navigate replace to="/forbidden" />
        : <Outlet />
  }
}

export function RoleRoute({ allowed }: { allowed: readonly UserRole[] }) {
  return <ProtectedRoute roles={allowed} />
}
