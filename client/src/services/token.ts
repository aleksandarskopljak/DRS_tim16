const key = 'drs.accessToken'
const listeners = new Set<() => void>()

function restore() {
  try {
    return sessionStorage.getItem(key) || null
  } catch {
    return null
  }
}

let token = restore()
let revision = 0

export function tokenRevision() {
  return revision
}

export function getToken() {
  return token
}

export function subscribe(listener: () => void) {
  listeners.add(listener)
  return () => { listeners.delete(listener) }
}

export function setToken(value: string | null) {
  token = value || null
  revision++
  try {
    if (token) sessionStorage.setItem(key, token)
    else sessionStorage.removeItem(key)
  } catch {
    // Memory remains authoritative if the browser blocks storage.
    try { sessionStorage.removeItem(key) } catch { /* storage disabled */ }
  }
  listeners.forEach(listener => listener())
}

export function clearToken() {
  setToken(null)
}
