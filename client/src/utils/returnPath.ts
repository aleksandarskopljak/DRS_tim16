// Only registered protected destinations may be resumed after login.
export function returnPath(value: unknown) {
  return value === '/protected' || value === '/admin' || value === '/profile' ||
    value === '/role-requests' ? value : '/'
}
