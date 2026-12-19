import axios from 'axios'
import { clearToken, getToken } from '../services/token'
import { apiError } from './errors'

const baseURL = import.meta.env.VITE_API_URL || 'http://localhost:5000/api'
const backend = new URL(baseURL, window.location.href)
const prefix = backend.pathname.replace(/\/+$/, '') + '/'
const api = axios.create({
  baseURL,
  timeout: 10000,
  headers: { 'Content-Type': 'application/json' },
})

api.interceptors.request.use(config => {
  config.headers.delete('Authorization')
  const url = new URL(api.getUri(config), window.location.href)
  const path = url.pathname.slice(prefix.length)
  const token = getToken()
  if (token && url.origin === backend.origin && url.pathname.startsWith(prefix)
      && !/^(auth\/(login|register)|health)(\/|$)/.test(path)) {
    config.headers.set('Authorization', 'Bearer ' + token)
  }
  return config
}, (error: unknown) => { throw error }, { synchronous: true })

api.interceptors.response.use(response => response, async (reason: unknown) => {
  if (axios.isAxiosError(reason) && reason.response?.data instanceof Blob) {
    try {
      reason.response.data = JSON.parse(await reason.response.data.text())
    } catch {
      // Preserve the HTTP status for non-JSON responses.
    }
  }
  const error = apiError(reason)
  const token = getToken()
  if (token && error.status === 401 &&
      ['UNAUTHORIZED', 'TOKEN_EXPIRED', 'TOKEN_REVOKED'].includes(error.code) &&
      axios.isAxiosError(reason) && reason.config?.headers.get('Authorization') === 'Bearer ' + token) {
    clearToken()
  }
  return Promise.reject(error)
})

export default api
