const BASE = (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/$/, '') ?? ''
const TOKEN_KEY = 'tj.token'

export const auth = {
  get token() {
    return localStorage.getItem(TOKEN_KEY)
  },
  get userId() {
    const body = this.token?.split('.')[0]
    if (!body) return null
    try {
      const payload = JSON.parse(atob(body.replace(/-/g, '+').replace(/_/g, '/')))
      return typeof payload.sub === 'number' ? String(payload.sub) : null
    } catch {
      return null
    }
  },
  set(token: string | null) {
    if (token) localStorage.setItem(TOKEN_KEY, token)
    else localStorage.removeItem(TOKEN_KEY)
  },
}

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  if (auth.token) headers.set('Authorization', `Bearer ${auth.token}`)
  if (init.body && !(init.body instanceof FormData) && !headers.has('Content-Type'))
    headers.set('Content-Type', 'application/json')
  const res = await fetch(`${BASE}${path}`, { ...init, headers })
  if (!res.ok) {
    let msg = res.statusText
    try {
      const j = await res.json()
      msg = typeof j.detail === 'string' ? j.detail : JSON.stringify(j.detail ?? j)
    } catch {
      /* not json */
    }
    if (res.status === 401 && auth.token && path !== '/api/auth/login') {
      auth.set(null)
      window.dispatchEvent(new Event('tj-logout'))
    }
    throw new ApiError(res.status, msg)
  }
  const ct = res.headers.get('content-type') || ''
  return (ct.includes('application/json') ? res.json() : res.text()) as Promise<T>
}

export const apiUrl = (path: string) => `${BASE}${path}`

export function qs(params: Record<string, string | number | undefined | null>) {
  const p = new URLSearchParams()
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') p.set(k, String(v))
  })
  const s = p.toString()
  return s ? `?${s}` : ''
}
