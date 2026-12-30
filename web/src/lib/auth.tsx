import { createContext, use, useState, type ReactNode } from 'react'
import { getJson, request } from './api'
import { clearSyncedData } from './queue'
import type { User } from './types'

interface Login { token: string; user: User }

interface AuthValue extends Login {
  login: (email: string, password: string) => Promise<void>
  logout: () => Promise<void>
}

const STORAGE_KEY = 'syncroll-login'

/*
 * The login is remembered, so a teacher can open the app offline.
 * The token itself still expires on the server after 30 minutes.
 */
function readLogin(): Login | null {
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEY) ?? 'null')
  } catch {
    return null
  }
}

async function requestLogin(email: string, password: string): Promise<Login> {
  const response = await request('/auth/login', null, {
    method: 'POST',
    body: new URLSearchParams({ username: email, password }),
  })
  const { access_token: token } = await response.json()

  return { token, user: await getJson<User>('/auth/me', token) }
}

const AuthContext = createContext<AuthValue | null>(null)

export function AuthProvider({ children, loginPage }: {
  children: ReactNode
  loginPage: (login: AuthValue['login']) => ReactNode
}) {
  const [current, setCurrent] = useState(readLogin)

  const login = async (email: string, password: string) => {
    const next = await requestLogin(email, password)
    localStorage.setItem(STORAGE_KEY, JSON.stringify(next))
    setCurrent(next)
  }

  if (!current) return loginPage(login)

  const logout = async () => {
    await clearSyncedData(current.user.id)
    localStorage.removeItem(STORAGE_KEY)
    setCurrent(null)
  }

  return <AuthContext value={{ ...current, login, logout }}>{children}</AuthContext>
}

export function useAuth(): AuthValue {
  const value = use(AuthContext)
  if (!value) throw new Error('useAuth must be used inside AuthProvider')
  return value
}
