const apiBase = `${import.meta.env.BASE_URL}api`

export class ApiError extends Error {
  constructor(readonly status: number, readonly detail?: string) {
    super(detail || `Request failed (${status})`)
  }
}

export async function api<T>(
  path: string,
  options: RequestInit & { csrf?: string } = {},
): Promise<T> {
  const headers = new Headers(options.headers)
  if (options.body && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json')
  if (options.csrf) headers.set('X-CSRF-Token', options.csrf)
  const response = await fetch(`${apiBase}${path}`, {
    ...options,
    headers,
    credentials: 'include',
  })
  if (!response.ok) {
    let detail: string | undefined
    try {
      const payload = await response.json()
      if (typeof payload.detail === 'string') detail = payload.detail
    } catch {
      // Keep the HTTP fallback when the response is not JSON.
    }
    throw new ApiError(response.status, detail)
  }
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

export const eventsUrl = `${apiBase}/events`
