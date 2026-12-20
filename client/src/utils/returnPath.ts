// Only registered protected destinations may be resumed after login.
export function returnPath(value: unknown) {
  return value === '/protected' || value === '/admin' || value === '/profile' ||
    value === '/role-requests' || value === '/trails' || value === '/trails/new' ||
    (typeof value === 'string' && /^\/trails\/[1-9][0-9]{0,9}(\/edit)?$/.test(value)) ? value : '/'
}
