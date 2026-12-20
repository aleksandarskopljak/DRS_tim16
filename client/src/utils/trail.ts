import { validTrailId } from '../api/trails'

export function duration(minutes: number) {
  const hours = Math.floor(minutes / 60)
  const rest = minutes % 60
  return [hours && hours + ' h', rest && rest + ' min'].filter(Boolean).join(' ')
}

// A one-time message passed through router state (for example after deletion).
export function notice(state: unknown) {
  return typeof state === 'object' && state !== null && 'notice' in state &&
    typeof state.notice === 'string' ? state.notice : ''
}

export function trailId(param: string | undefined) {
  const id = /^[1-9][0-9]{0,9}$/.test(param ?? '') ? Number(param) : NaN
  return validTrailId(id) ? id : null
}
