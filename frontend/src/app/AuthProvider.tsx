import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { Outlet, useLocation, useMatches, useNavigate } from 'react-router'
import { client, registerUnauthorizedHandler, type CurrentUser } from '../api/client.ts'
import { LoadingState } from '../components/LoadingState.tsx'
import { useI18n } from '../i18n/I18nProvider.tsx'

type AuthStatus = 'loading' | 'anonymous' | 'ready'

type AuthContextValue = {
  user: CurrentUser | null
  setUser: (user: CurrentUser | null) => void
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext)
  if (value === null) throw new Error('auth missing')
  return value
}

export function useCurrentUser(): CurrentUser {
  const { user } = useAuth()
  if (user === null) throw new Error('user missing')
  return user
}

function authGate(matches: { handle?: unknown }[]): 'public' | 'login' | 'app' {
  let login = false
  for (const match of matches) {
    const handle = match.handle
    if (typeof handle !== 'object' || handle === null || !('auth' in handle)) continue
    if (handle.auth === 'public') return 'public'
    if (handle.auth === 'login') login = true
  }
  return login ? 'login' : 'app'
}

export function AuthProvider() {
  const navigate = useNavigate()
  const location = useLocation()
  const matches = useMatches()
  const { t } = useI18n()
  const navigateRef = useRef(navigate)
  const locationRef = useRef(location)
  const matchesRef = useRef(matches)
  navigateRef.current = navigate
  locationRef.current = location
  matchesRef.current = matches
  const [session, setSession] = useState<{ status: AuthStatus; user: CurrentUser | null }>({
    status: 'loading',
    user: null,
  })
  const setUser = useCallback((user: CurrentUser | null) => {
    setSession({ status: user === null ? 'anonymous' : 'ready', user })
  }, [])
  const setUserRef = useRef(setUser)
  setUserRef.current = setUser

  useEffect(() => {
    const redirectToLogin = () => {
      if (authGate(matchesRef.current) === 'login') return
      const current = locationRef.current
      const next = `${current.pathname}${current.search}`
      navigateRef.current(`/login?next=${encodeURIComponent(next)}`)
    }
    registerUnauthorizedHandler(() => {
      setUserRef.current(null)
      redirectToLogin()
    })
    const controller = new AbortController()
    let active = true
    client.GET('/api/auth/me', { signal: controller.signal }).then(
      (result) => {
        if (!active) return
        if (result.response.ok && result.data !== undefined) {
          setUserRef.current(result.data)
          return
        }
        setUserRef.current(null)
        const gate = authGate(matchesRef.current)
        if (result.response.status === 401 && (gate === 'login' || gate === 'public')) return
        redirectToLogin()
      },
      (reason: unknown) => {
        if (!active) return
        if (reason instanceof DOMException && reason.name === 'AbortError') return
        setUserRef.current(null)
        redirectToLogin()
      },
    )
    return () => {
      active = false
      controller.abort()
      registerUnauthorizedHandler(null)
    }
  }, [])

  const value = useMemo(() => ({ user: session.user, setUser }), [session.user, setUser])
  let body: ReactNode
  const gate = authGate(matches)
  const holdAnonymous = session.status === 'anonymous' && gate === 'app'
  if (session.status === 'loading' || holdAnonymous) {
    body = <LoadingState label={t('common.loadingSession')} />
  } else {
    body = <Outlet />
  }

  return <AuthContext.Provider value={value}>{body}</AuthContext.Provider>
}
