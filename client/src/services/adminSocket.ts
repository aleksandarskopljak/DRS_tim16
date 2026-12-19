import { io } from 'socket.io-client'
import { getToken, subscribe, tokenRevision } from './token'

export type Connection = 'Povezivanje' | 'Povezano' | 'Prekinuto'

export function connectAdmin(revision: number, status: (state: Connection) => void,
  sync: () => void, created: () => void) {
  const token = getToken()
  if (!token || revision !== tokenRevision()) return
  const base = import.meta.env.VITE_SOCKET_URL || 'http://localhost:5000'
  const socket = io(new URL('/admin', base).href, {
    auth: { token }, autoConnect: false, forceNew: true, transports: ['websocket'],
  })
  let active = true
  function connected() {
    if (!active) return
    status('Povezano')
    sync()
  }
  function offline() {
    if (active) status('Prekinuto')
  }
  function notify() {
    if (active) created()
  }
  function close() {
    if (!active) return
    active = false
    unsubscribe()
    socket.off('connect', connected)
    socket.off('disconnect', offline)
    socket.off('connect_error', offline)
    socket.off('role_request_created', notify)
    socket.disconnect()
  }
  const unsubscribe = subscribe(close)
  socket.on('connect', connected)
  socket.on('disconnect', offline)
  socket.on('connect_error', offline)
  socket.on('role_request_created', notify)
  socket.connect()
  return close
}
