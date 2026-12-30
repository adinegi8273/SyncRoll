const BASE = '/api/v1'

/** The server answered, but with an error. */
export class ApiError extends Error {
  constructor(readonly status: number, message: string) {
    super(message)
  }
}

/** The server did not answer: no internet, or the server is down. */
export class NetworkError extends Error {}

function readDetail(body: unknown, status: number): string {
  const detail = (body as { detail?: unknown } | null)?.detail

  if (typeof detail === 'string') return detail

  // FastAPI validation errors are a list, one item for each field.
  if (Array.isArray(detail)) {
    return detail
      .map((item) => `${item.loc?.at(-1) ?? 'value'}: ${item.msg}`)
      .join('; ')
  }

  return `The server answered with an error (${status})`
}

export async function request(
  path: string,
  token: string | null,
  options: RequestInit = {},
): Promise<Response> {
  const headers = new Headers(options.headers)
  if (token) headers.set('Authorization', `Bearer ${token}`)

  let response: Response
  try {
    response = await fetch(BASE + path, {
      ...options,
      headers,
      signal: options.signal ?? AbortSignal.timeout(20_000),
    })
  } catch {
    throw new NetworkError('Cannot reach the server. Check your connection')
  }

  if (!response.ok) {
    const body = await response.json().catch(() => null)
    throw new ApiError(response.status, readDetail(body, response.status))
  }

  return response
}

export async function getJson<T>(path: string, token: string | null): Promise<T> {
  return (await request(path, token)).json()
}

export async function sendJson<T>(
  method: 'POST' | 'PATCH' | 'DELETE',
  path: string,
  token: string | null,
  body?: unknown,
): Promise<T> {
  const response = await request(path, token, {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  })

  return response.status === 204 ? (undefined as T) : response.json()
}
