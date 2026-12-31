/** Loads the app again: the only way to be sure that nothing read before stays in memory. */
export function riparti(indirizzo: string): void {
  window.location.replace(indirizzo)
}

/** `indirizzo` if it is a page of this app (it may come from the address bar), else the Home. */
export function paginaInterna(indirizzo: unknown): string {
  if (typeof indirizzo !== 'string' || !indirizzo.startsWith('/')) return '/'
  const url = new URL(indirizzo, window.location.origin)
  return url.origin === window.location.origin ? url.pathname + url.search + url.hash : '/'
}
