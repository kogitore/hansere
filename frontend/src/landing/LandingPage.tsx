import { Moon, Sun } from 'lucide-react'
import { useEffect, useId, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { client, type components, type ErrorResponse } from '../api/client.ts'
import { useAuth } from '../app/AuthProvider.tsx'
import { ErrorAlert } from '../components/ErrorAlert.tsx'
import { toErrorResponse } from '../components/errors.ts'
import { LanguageMenu } from '../components/LanguageSwitcher.tsx'
import { useI18n } from '../i18n/I18nProvider.tsx'
import type { Locale } from '../i18n/locale.ts'
import './landing.css'

const themeKey = 'hansere.landing.theme'
const sourceHref = 'https://github.com/kogitore/hansere'
const makerHref = 'https://kogitore.com'
const sections = [
  ['problem', 'landing.nav.problem'],
  ['product', 'landing.nav.product'],
  ['flow', 'landing.nav.flow'],
  ['roles', 'landing.nav.roles'],
  ['source', 'landing.nav.source'],
] as const
const problems = ['landing.problem.1', 'landing.problem.2', 'landing.problem.3', 'landing.problem.4'] as const
const steps = ['landing.flow.1', 'landing.flow.2', 'landing.flow.3', 'landing.flow.4', 'landing.flow.5', 'landing.flow.6'] as const

type DemoAccount = components['schemas']['DemoAccount']
type RoleName = 'core' | 'satellite'
type Offer = { role: RoleName; account: string }
type OptionsState =
  | { status: 'loading' }
  | { status: 'unavailable' }
  | { status: 'ready'; offers: Offer[] }

function readTheme(): 'dark' | 'light' {
  try {
    const stored = localStorage.getItem(themeKey)
    if (stored === 'light' || stored === 'dark') return stored
  } catch {
    return 'dark'
  }
  return 'dark'
}

function isOffer(value: unknown, role: RoleName): value is { role: RoleName; account: string } {
  if (typeof value !== 'object' || value === null) return false
  if (!('role' in value) || !('account' in value)) return false
  return value.role === role && typeof value.account === 'string' && value.account.length > 0
}

function readOffers(data: unknown): Offer[] {
  if (typeof data !== 'object' || data === null || !('demo_accounts' in data)) return []
  const rows = data.demo_accounts
  if (!Array.isArray(rows)) return []
  const offers: Offer[] = []
  for (const role of ['core', 'satellite'] as const) {
    for (const row of rows) {
      if (!isOffer(row, role)) continue
      offers.push({ role, account: row.account })
      break
    }
  }
  return offers
}

function shotSrc(kind: 'core' | 'satellite', locale: Locale): string {
  return `/landing/${kind}-${locale}.webp`
}

function SectionLinks({ active }: { active: string }) {
  const { t } = useI18n()
  return (
    <>
      {sections.map(([id, key]) => (
        <a key={id} href={`#${id}`} aria-current={active === id ? 'true' : undefined}>
          {t(key)}
        </a>
      ))}
    </>
  )
}

function DemoButton({
  id,
  offer,
  pendingId,
  onPress,
}: {
  id: string
  offer: Offer
  pendingId: string | null
  onPress: (id: string, account: string) => void
}) {
  const { t } = useI18n()
  const busy = pendingId === id
  const label = t(busy ? 'landing.cta.busy' : offer.role === 'core' ? 'landing.cta.core' : 'landing.cta.satellite')
  return (
    <button
      type="button"
      className="lp-btn lp-btn-primary"
      disabled={pendingId !== null}
      aria-busy={busy ? true : undefined}
      onClick={() => onPress(id, offer.account)}
    >
      {label}
    </button>
  )
}

function CtaGroup({
  slot,
  offers,
  status,
  pendingId,
  error,
  onPress,
}: {
  slot: string
  offers: readonly Offer[]
  status: OptionsState['status']
  pendingId: string | null
  error: ErrorResponse | null
  onPress: (id: string, account: string) => void
}) {
  const { t } = useI18n()
  return (
    <div className="lp-cta" role="group" aria-label={t('landing.cta.group')}>
      {status === 'unavailable' ? (
        <Link className="lp-btn lp-btn-secondary" to="/login">
          {t('landing.logIn')}
        </Link>
      ) : null}
      {status === 'ready'
        ? offers.map((offer) => (
            <DemoButton
              key={offer.role}
              id={`${slot}-${offer.role}`}
              offer={offer}
              pendingId={pendingId}
              onPress={onPress}
            />
          ))
        : null}
      <ErrorAlert error={status === 'ready' ? error : null} />
    </div>
  )
}

export function LandingPage() {
  const { locale, t } = useI18n()
  const { setUser } = useAuth()
  const navigate = useNavigate()
  const navId = useId()
  const lock = useRef(false)
  const [theme, setTheme] = useState(readTheme)
  const [menuOpen, setMenuOpen] = useState(false)
  const [active, setActive] = useState('')
  const [options, setOptions] = useState<OptionsState>({ status: 'loading' })
  const [pendingId, setPendingId] = useState<string | null>(null)
  const [error, setError] = useState<ErrorResponse | null>(null)
  const themeLabel = theme === 'dark' ? t('landing.theme.toLight') : t('landing.theme.toDark')
  const offers = options.status === 'ready' ? options.offers : []
  const coreOffer = offers.find((offer) => offer.role === 'core') ?? null
  const satelliteOffer = offers.find((offer) => offer.role === 'satellite') ?? null

  useEffect(() => {
    const previous = document.title
    document.title = t('landing.meta.title')
    return () => {
      document.title = previous
    }
  }, [locale, t])

  useEffect(() => {
    if (typeof IntersectionObserver !== 'function') return
    const nodes = sections
      .map(([id]) => document.getElementById(id))
      .filter((node): node is HTMLElement => node !== null)
    if (nodes.length === 0) return
    const observer = new IntersectionObserver(
      (entries) => {
        const visible = entries
          .filter((entry) => entry.isIntersecting)
          .sort((left, right) => right.intersectionRatio - left.intersectionRatio)[0]
        if (visible !== undefined) setActive(visible.target.id)
      },
      { rootMargin: '-20% 0% -55% 0%', threshold: [0.15, 0.4, 0.75] },
    )
    for (const node of nodes) observer.observe(node)
    return () => observer.disconnect()
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    let activeRequest = true
    client.GET('/api/auth/options', { signal: controller.signal }).then(
      (result) => {
        if (!activeRequest) return
        if (!result.response.ok || result.data === undefined) {
          setOptions({ status: 'unavailable' })
          return
        }
        const next = readOffers(result.data)
        setOptions(next.length > 0 ? { status: 'ready', offers: next } : { status: 'unavailable' })
      },
      () => {
        if (!activeRequest) return
        setOptions({ status: 'unavailable' })
      },
    )
    return () => {
      activeRequest = false
      controller.abort()
    }
  }, [])

  function toggleTheme() {
    const next = theme === 'dark' ? 'light' : 'dark'
    setTheme(next)
    localStorage.setItem(themeKey, next)
  }

  function press(id: string, account: string) {
    if (lock.current) return
    lock.current = true
    setPendingId(id)
    setError(null)
    void signIn(account)
  }

  async function signIn(account: string) {
    try {
      const result = await client.POST('/api/auth/demo-login', { body: { account: account as DemoAccount } })
      if (result.response.ok && result.data !== undefined) {
        setUser(result.data)
        navigate(result.data.role === 'satellite' ? '/purchase-orders' : '/')
        return
      }
      setError(toErrorResponse(result.error, result.response))
    } catch (reason) {
      setError(toErrorResponse(reason))
    }
    lock.current = false
    setPendingId(null)
  }

  return (
    <div className="lp" data-theme={theme}>
      <a className="lp-skip" href="#main">
        {t('landing.skip')}
      </a>
      <header className="lp-header">
        <div className="lp-bar">
          <span className="lp-brand" translate="no">
            {t('landing.brand')}
          </span>
          <button
            type="button"
            className="lp-nav-toggle"
            aria-expanded={menuOpen}
            aria-controls={navId}
            onClick={() => setMenuOpen((open) => !open)}
          >
            {t('landing.nav.menu')}
          </button>
          <nav id={navId} className="lp-nav" aria-label={t('landing.nav.label')} data-open={menuOpen ? 'true' : 'false'}>
            <SectionLinks active={active} />
          </nav>
          <div className="lp-tools">
            <LanguageMenu />
            <button type="button" className="lp-icon-btn" aria-label={themeLabel} onClick={toggleTheme}>
              {theme === 'dark' ? <Sun aria-hidden="true" /> : <Moon aria-hidden="true" />}
            </button>
            <Link className="lp-header-login" to="/login">
              {t('landing.logIn')}
            </Link>
          </div>
        </div>
      </header>
      <main id="main">
        <section className="lp-section lp-band-canvas">
          <div className="lp-wrap">
            <div className="lp-hero-frame">
              <div className="lp-hero-bg" aria-hidden="true">
                <div className="lp-hero-glow" />
                <div className="lp-hero-grid" />
              </div>
              <div className="lp-hero-copy lp-narrow">
                <p className="lp-eyebrow">{t('landing.hero.eyebrow')}</p>
                <h1>{t('landing.hero.title')}</h1>
                <p className="lp-lead">{t('landing.hero.tagline')}</p>
                <CtaGroup
                  slot="hero"
                  offers={offers}
                  status={options.status}
                  pendingId={pendingId}
                  error={error}
                  onPress={press}
                />
                <p className="lp-muted">{t('landing.demoNote')}</p>
              </div>
            </div>
          </div>
        </section>
        <section id="problem" className="lp-section lp-band-raised">
          <div className="lp-wrap">
            <h2>{t('landing.problem.title')}</h2>
            <ul className="lp-cards lp-cards-4">
              {problems.map((key) => (
                <li key={key} className="lp-card">
                  {t(key)}
                </li>
              ))}
            </ul>
          </div>
        </section>
        <section id="product" className="lp-section lp-band-canvas">
          <div className="lp-wrap">
            <h2>{t('landing.product.title')}</h2>
            <p className="lp-lead">{t('landing.product.body')}</p>
            <div className="lp-shots">
              <figure className="lp-shot">
                <img
                  src={shotSrc('core', locale)}
                  alt={t('landing.product.coreAlt')}
                  width={1440}
                  height={900}
                  loading="lazy"
                  decoding="async"
                />
                <figcaption>{t('landing.product.coreCaption')}</figcaption>
              </figure>
              <figure className="lp-shot">
                <img
                  src={shotSrc('satellite', locale)}
                  alt={t('landing.product.satelliteAlt')}
                  width={1440}
                  height={900}
                  loading="lazy"
                  decoding="async"
                />
                <figcaption>{t('landing.product.satelliteCaption')}</figcaption>
              </figure>
            </div>
          </div>
        </section>
        <section id="flow" className="lp-section lp-band-raised">
          <div className="lp-wrap">
            <div className="lp-narrow">
              <h2>{t('landing.flow.title')}</h2>
              <ol className="lp-flow">
                {steps.map((key) => (
                  <li key={key}>{t(key)}</li>
                ))}
              </ol>
            </div>
          </div>
        </section>
        <section id="roles" className="lp-section lp-band-canvas">
          <div className="lp-wrap">
            <h2>{t('landing.roles.title')}</h2>
            <div className="lp-cards lp-cards-2">
              <article className="lp-card lp-stack">
                <h3>{t('landing.roles.coreTitle')}</h3>
                <p>{t('landing.roles.coreBody')}</p>
                {coreOffer !== null ? (
                  <DemoButton id="roles-core" offer={coreOffer} pendingId={pendingId} onPress={press} />
                ) : null}
              </article>
              <article className="lp-card lp-stack">
                <h3>{t('landing.roles.satelliteTitle')}</h3>
                <p>{t('landing.roles.satelliteBody')}</p>
                {satelliteOffer !== null ? (
                  <DemoButton id="roles-satellite" offer={satelliteOffer} pendingId={pendingId} onPress={press} />
                ) : null}
              </article>
            </div>
            <div className="lp-roles-alert">
              <ErrorAlert error={options.status === 'ready' ? error : null} />
            </div>
          </div>
        </section>
        <section id="source" className="lp-section lp-band-raised">
          <div className="lp-wrap">
            <div className="lp-cards lp-cards-2">
              <article className="lp-card lp-stack">
                <h2 className="lp-card-title">{t('landing.source.title')}</h2>
                <p>{t('landing.source.body')}</p>
                <a className="lp-accent-link" href={sourceHref}>
                  {t('landing.source.link')}
                </a>
              </article>
              <article className="lp-card lp-stack">
                <h2 className="lp-card-title">{t('landing.name.title')}</h2>
                <p>{t('landing.name.body')}</p>
              </article>
            </div>
          </div>
        </section>
        <section className="lp-section lp-band-canvas">
          <div className="lp-wrap">
            <div className="lp-final">
              <div className="lp-narrow lp-stack">
                <h2>{t('landing.final.title')}</h2>
                <p className="lp-lead">{t('landing.final.body')}</p>
                <CtaGroup
                  slot="final"
                  offers={offers}
                  status={options.status}
                  pendingId={pendingId}
                  error={error}
                  onPress={press}
                />
              </div>
            </div>
          </div>
        </section>
      </main>
      <footer className="lp-footer">
        <div className="lp-wrap lp-stack">
          <p>{t('landing.footer.note')}</p>
          <a className="lp-accent-link" href={sourceHref}>
            {t('landing.source.link')}
          </a>
          <p>
            {t('landing.footer.credit')}
            {' '}
            <a className="lp-accent-link" href={makerHref} translate="no">
              {t('landing.footer.site')}
            </a>
          </p>
        </div>
      </footer>
    </div>
  )
}
