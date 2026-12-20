/** Tiny fetch wrapper for the FastAPI backend (proxied at /api in dev). */
const TOKEN_KEY = 'eh_token'

export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (t: string) => localStorage.setItem(TOKEN_KEY, t),
  clear: () => localStorage.removeItem(TOKEN_KEY),
}

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

const BASE = (import.meta.env.VITE_API_URL as string | undefined) ?? ''

export async function api<T = unknown>(path: string, init: RequestInit & { json?: unknown } = {}): Promise<T> {
  const headers = new Headers(init.headers)
  const token = tokenStore.get()
  if (token) headers.set('Authorization', `Bearer ${token}`)
  let body = init.body
  if (init.json !== undefined) {
    headers.set('Content-Type', 'application/json')
    body = JSON.stringify(init.json)
  }
  const res = await fetch(`${BASE}/api${path}`, { ...init, headers, body })
  if (res.status === 401 && token) {
    tokenStore.clear()
    if (!location.pathname.startsWith('/sign-in')) location.href = '/sign-in'
  }
  if (!res.ok) {
    // HTTP/2 has no status text, so an empty message would show nothing at all.
    let msg = res.status >= 502 && res.status <= 504 ? 'The server is not answering. Try again in a minute.' : res.statusText || `Request failed (${res.status})`
    try {
      const j = await res.json()
      if (j && j.detail !== undefined) msg = typeof j.detail === 'string' ? j.detail : JSON.stringify(j.detail)
    } catch { /* not json */ }
    throw new ApiError(res.status, msg)
  }
  if (res.status === 204) return undefined as T
  return res.json() as Promise<T>
}

export const post = <T = unknown>(path: string, json?: unknown) => api<T>(path, { method: 'POST', json })
export const put = <T = unknown>(path: string, json?: unknown) => api<T>(path, { method: 'PUT', json })
export const patch = <T = unknown>(path: string, json?: unknown) => api<T>(path, { method: 'PATCH', json })
export const del = <T = unknown>(path: string) => api<T>(path, { method: 'DELETE' })
