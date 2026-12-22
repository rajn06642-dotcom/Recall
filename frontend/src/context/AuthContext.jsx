import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { api } from '../services/api'
import { setUnauthorizedHandler } from '../services/http'
import authFixture from '../mocks/auth.json'
import { safeGetStorage, safeRemoveStorage, safeSetStorage } from '../utils/format'

const AuthContext = createContext(null)

function readInitialStudent() {
  const raw = safeGetStorage('kp-student')
  if (!raw) return null
  try {
    return JSON.parse(raw)
  } catch {
    return null
  }
}

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => safeGetStorage('kp-token'))
  const [student, setStudent] = useState(() => readInitialStudent())

  const persistSession = useCallback((nextToken, nextStudent) => {
    setToken(nextToken)
    setStudent(nextStudent)
    safeSetStorage('kp-token', nextToken)
    safeSetStorage('kp-student', JSON.stringify(nextStudent))
  }, [])

  const login = useCallback(
    async (credentials) => {
      const data = await api.login(credentials)
      persistSession(data.token, data.student)
      return data
    },
    [persistSession]
  )

  const register = useCallback(
    async (payload) => {
      const data = await api.register(payload)
      persistSession(data.token, data.student)
      return data
    },
    [persistSession]
  )

  const googleLogin = useCallback(
    async (credential) => {
      const data = await api.googleLogin(credential)
      persistSession(data.token, data.student)
      return data
    },
    [persistSession]
  )

  const continueAsDemo = useCallback(async () => {
    if (String(import.meta.env.VITE_USE_MOCKS).toLowerCase() === 'true') {
      persistSession(authFixture.token, authFixture.student)
      return { token: authFixture.token, student: authFixture.student }
    }
    const data = await api.login({
      email: 'demo@knowledgepulse.ai',
      password: 'DemoPass123!',
    })
    persistSession(data.token, data.student)
    return data
  }, [persistSession])

  const logout = useCallback(() => {
    setToken(null)
    setStudent(null)
    safeRemoveStorage('kp-token')
    safeRemoveStorage('kp-student')
  }, [])

  useEffect(() => {
    setUnauthorizedHandler(logout)
    return () => setUnauthorizedHandler(null)
  }, [logout])

  const value = useMemo(
    () => ({
      token,
      student,
      isAuthenticated: Boolean(token && student),
      login,
      register,
      googleLogin,
      continueAsDemo,
      logout,
    }),
    [token, student, login, register, googleLogin, continueAsDemo, logout]
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}
