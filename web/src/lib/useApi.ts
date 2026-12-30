import { useCallback, useEffect, useState } from 'react'
import { ApiError, getJson, sendJson } from './api'
import { useAuth } from './auth'

/** Load data from the API. `path` can be null when there is nothing to load yet. */
export function useApi<T>(path: string | null) {
  const { user, token, logout } = useAuth()
  const [state, setState] = useState<{ path: string | null; data?: T; error?: string }>({ path })
  const [version, setVersion] = useState(0)

  useEffect(() => {
    if (!path) return
    let active = true

    getJson<T>(path, token)
      .then((data) => active && setState({ path, data }))
      .catch((error: Error) => {
        if (!active) return
        const loginExpired = error instanceof ApiError && error.status === 401
        // Teachers stay in the app, because they can still work offline.
        if (loginExpired && user.role !== 'faculty') void logout()
        else if (loginExpired) setState({ path, error: 'Log in again to see this page' })
        else setState((old) => ({ ...old, path, error: error.message }))
      })

    return () => { active = false }
    // logout changes on every render, so it is left out on purpose.
  }, [path, token, version])

  const reload = useCallback(() => setVersion((value) => value + 1), [])
  const current = state.path === path ? state : { path }

  return { data: current.data, error: current.error, reload }
}

export function useSend() {
  const { token } = useAuth()
  return <T,>(method: 'POST' | 'PATCH' | 'DELETE', path: string, body?: unknown) =>
    sendJson<T>(method, path, token, body)
}
