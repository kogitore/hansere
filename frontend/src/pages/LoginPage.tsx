import { Button } from '@ui-sdk/react/button'
import { Field, FieldLabel } from '@ui-sdk/react/field'
import { Input } from '@ui-sdk/react/input'
import { PasswordInput, PasswordInputControl, PasswordInputToggle } from '@ui-sdk/react/password-input'
import { useEffect, useRef, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router'
import { client, type CurrentUser, type DemoAccountOption, type UserRole } from '../api/client.ts'
import { useAuth } from '../app/AuthProvider.tsx'
import { ErrorAlert } from '../components/ErrorAlert.tsx'
import { toErrorResponse } from '../components/errors.ts'
import { LanguageSwitcher } from '../components/LanguageSwitcher.tsx'
import type { MessageKey } from '../i18n/catalog.ts'
import { useI18n } from '../i18n/I18nProvider.tsx'
import { ThinkingSteps, loginSteps, thinkingEnabled, useThinking } from '../thinking/index.ts'

function isSameOriginPath(value: string): boolean {
  if (!value.startsWith('/')) return false
  if (value.startsWith('//')) return false
  if (value.includes('\\')) return false
  if (value.includes('://')) return false
  return true
}

function destinationFor(role: UserRole, next: string | null): string {
  if (next !== null && isSameOriginPath(next)) return next
  if (role === 'satellite') return '/purchase-orders'
  return '/'
}

type SignIn = () => Promise<{ data?: CurrentUser; error?: unknown; response: Response }>

function visitorEntries(accounts: DemoAccountOption[]): Array<{ key: MessageKey; demo: DemoAccountOption }> {
  const visitors: Array<{ key: MessageKey; demo: DemoAccountOption | undefined }> = [
    { key: 'auth.loginAsBuyer', demo: accounts.find((demo) => demo.role === 'core') },
    { key: 'auth.loginAsSupplier', demo: accounts.find((demo) => demo.role === 'satellite') },
  ]
  return visitors.filter((visitor): visitor is { key: MessageKey; demo: DemoAccountOption } => visitor.demo !== undefined)
}

export function LoginPage() {
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const { setUser } = useAuth()
  const { t } = useI18n()
  const thinking = useThinking()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<ReturnType<typeof toErrorResponse> | null>(null)
  const enterTimer = useRef<number | null>(null)
  const [demoAccounts, setDemoAccounts] = useState<DemoAccountOption[]>([])
  const visitors = visitorEntries(demoAccounts)

  useEffect(() => {
    let active = true
    client.GET('/api/auth/options').then(
      (options) => {
        if (!active || !options.response.ok || options.data === undefined) return
        if (Array.isArray(options.data.demo_accounts)) setDemoAccounts(options.data.demo_accounts)
      },
      () => undefined,
    )
    return () => {
      active = false
    }
  }, [])

  useEffect(() => {
    const timer = enterTimer
    return () => {
      if (timer.current !== null) window.clearTimeout(timer.current)
    }
  }, [])

  async function submit() {
    if (username.length === 0 || password.length === 0) {
      setError({ code: 'credentials_required', message: t('errors.credentials_required') })
      return
    }
    await enter(() => client.POST('/api/auth/login', { body: { username, password } }))
  }

  async function enter(signIn: SignIn) {
    setError(null)
    try {
      const verify = loginSteps({ displayName: '', purchaseOrderCount: 0 }).slice(0, 1)
      const signedIn = await thinking.run(verify, signIn)
      if (!signedIn.response.ok || signedIn.data === undefined) {
        setError(toErrorResponse(signedIn.error, signedIn.response))
        return
      }
      const account: CurrentUser = signedIn.data
      setUser(account)
      const workspace = loginSteps({ displayName: account.display_name, purchaseOrderCount: 0 }).slice(1, 2)
      const me = await thinking.run(workspace, () => client.GET('/api/auth/me'))
      if (!me.response.ok || me.data === undefined) {
        setError(toErrorResponse(me.error, me.response))
        return
      }
      setUser(me.data)
      const listed = await client.GET('/api/purchase-orders')
      if (!listed.response.ok || listed.data === undefined) {
        setError(toErrorResponse(listed.error, listed.response))
        return
      }
      const counted = loginSteps({ displayName: account.display_name, purchaseOrderCount: listed.data.total })
      await thinking.run(counted, async () => listed.data)
      if (enterTimer.current !== null) window.clearTimeout(enterTimer.current)
      const destination = destinationFor(account.role, searchParams.get('next'))
      const holdMs = thinkingEnabled() ? 0 : 300
      enterTimer.current = window.setTimeout(() => navigate(destination), holdMs)
    } catch (reason) {
      setError(toErrorResponse(reason))
    }
  }

  return (
    <div className="login-screen">
      <div className="login-card">
        <LanguageSwitcher />
        <form
          style={{ display: 'contents' }}
          noValidate
          onSubmit={(event) => {
            event.preventDefault()
            void submit()
          }}
        >
          <h1>{t('auth.logIn')}</h1>
          <div className="form-grid">
            <Field>
              <FieldLabel>{t('auth.username')}</FieldLabel>
              <Input value={username} onValueChange={setUsername} autoComplete="username" />
            </Field>
            <Field>
              <FieldLabel>{t('auth.password')}</FieldLabel>
              <PasswordInput className="login-password" value={password} onValueChange={setPassword} autoComplete="current-password">
                <PasswordInputControl className="login-password" />
                <PasswordInputToggle aria-label={t('auth.showPassword')}>{t('auth.show')}</PasswordInputToggle>
              </PasswordInput>
            </Field>
            <ErrorAlert error={error} />
            {thinking.steps.length > 0 ? <ThinkingSteps steps={thinking.steps} /> : null}
            <Button data-variant="solid" type="submit" disabled={thinking.running}>
              {t('auth.logIn')}
            </Button>
            {visitors.length > 0 ? (
              <div className="form-grid" role="group" aria-label={t('auth.demoGroup')}>
                {visitors.map(({ key, demo }) => (
                  <Button
                    key={demo.account}
                    type="button"
                    disabled={thinking.running}
                    onClick={() => void enter(() => client.POST('/api/auth/demo-login', { body: { account: demo.account } }))}
                  >
                    {t(key)}
                  </Button>
                ))}
              </div>
            ) : null}
          </div>
        </form>
      </div>
    </div>
  )
}
