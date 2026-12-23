import { Moon, Sun } from 'lucide-react'
import { useEffect, useId, useRef, useState, type MouseEvent } from 'react'
import { Link, useLocation, useMatches, useNavigate } from 'react-router'
import { client, type components, type ErrorResponse } from '../api/client.ts'
import { useAuth } from '../app/AuthProvider.tsx'
import { ErrorAlert } from '../components/ErrorAlert.tsx'
import { toErrorResponse } from '../components/errors.ts'
import { LanguageMenu } from '../components/LanguageSwitcher.tsx'
import { useI18n } from '../i18n/I18nProvider.tsx'
import type { Locale } from '../i18n/locale.ts'
import pages from './pages.json'
import './landing.css'

const themeKey = 'hansere.landing.theme'
const sourceHref = 'https://github.com/kogitore/hansere'
const makerHref = 'https://kogitore.com'
const problems = ['landing.problem.1', 'landing.problem.2', 'landing.problem.3', 'landing.problem.4'] as const
const steps = ['landing.flow.1', 'landing.flow.2', 'landing.flow.3', 'landing.flow.4', 'landing.flow.5', 'landing.flow.6'] as const
const features = [
  {
    shot: 'orders',
    title: 'landing.features.orders.title',
    body: 'landing.features.orders.body',
    points: ['landing.features.orders.1', 'landing.features.orders.2', 'landing.features.orders.3'],
    alt: 'landing.features.orders.alt',
    caption: 'landing.features.orders.caption',
  },
  {
    shot: 'inbound',
    title: 'landing.features.inbound.title',
    body: 'landing.features.inbound.body',
    points: ['landing.features.inbound.1', 'landing.features.inbound.2', 'landing.features.inbound.3'],
    alt: 'landing.features.inbound.alt',
    caption: 'landing.features.inbound.caption',
  },
  {
    shot: 'quality',
    title: 'landing.features.quality.title',
    body: 'landing.features.quality.body',
    points: ['landing.features.quality.1', 'landing.features.quality.2', 'landing.features.quality.3'],
    alt: 'landing.features.quality.alt',
    caption: 'landing.features.quality.caption',
  },
  {
    shot: 'inventory',
    title: 'landing.features.inventory.title',
    body: 'landing.features.inventory.body',
    points: ['landing.features.inventory.1', 'landing.features.inventory.2', 'landing.features.inventory.3'],
    alt: 'landing.features.inventory.alt',
    caption: 'landing.features.inventory.caption',
  },
  {
    shot: 'scorecards',
    title: 'landing.features.scorecards.title',
    body: 'landing.features.scorecards.body',
    points: ['landing.features.scorecards.1', 'landing.features.scorecards.2', 'landing.features.scorecards.3'],
    alt: 'landing.features.scorecards.alt',
    caption: 'landing.features.scorecards.caption',
  },
  {
    shot: 'reports',
    title: 'landing.features.reports.title',
    body: 'landing.features.reports.body',
    points: ['landing.features.reports.1', 'landing.features.reports.2', 'landing.features.reports.3'],
    alt: 'landing.features.reports.alt',
    caption: 'landing.features.reports.caption',
  },
] as const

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

function featureShotSrc(shot: (typeof features)[number]['shot'], locale: Locale): string {
  return `/landing/${shot}-${locale}.webp`
}

function pageIdOf(matches: { handle?: unknown }[]): string {
  for (const match of matches) {
    const handle = match.handle
    if (typeof handle !== 'object' || handle === null) continue
    if (!('auth' in handle) || handle.auth !== 'public') continue
    if (!('pageId' in handle) || typeof handle.pageId !== 'string') continue
    return handle.pageId
  }
  return 'home'
}

function navKey(id: string) {
  if (id === 'product') return 'landing.nav.product' as const
  if (id === 'flow') return 'landing.nav.flow' as const
  if (id === 'about') return 'landing.nav.about' as const
  return null
}

function keepShownPage(event: MouseEvent<HTMLAnchorElement>) {
  if (event.button !== 0) return
  if (event.metaKey || event.altKey || event.ctrlKey || event.shiftKey) return
  event.preventDefault()
}

function titleKey(id: string) {
  if (id === 'product') return 'landing.page.product.title' as const
  if (id === 'flow') return 'landing.page.flow.title' as const
  if (id === 'about') return 'landing.page.about.title' as const
  return 'landing.meta.title' as const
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
  signedIn,
  offers,
  status,
  pendingId,
  error,
  onPress,
}: {
  slot: string
  signedIn: boolean
  offers: readonly Offer[]
  status: OptionsState['status']
  pendingId: string | null
  error: ErrorResponse | null
  onPress: (id: string, account: string) => void
}) {
  const { t } = useI18n()
  return (
    <div className="lp-cta" role="group" aria-label={t('landing.cta.group')}>
      {signedIn ? (
        <Link className="lp-btn lp-btn-secondary" to="/">
          {t('landing.openApp')}
        </Link>
      ) : null}
      {!signedIn && status === 'unavailable' ? (
        <Link className="lp-btn lp-btn-secondary" to="/login">
          {t('landing.logIn')}
        </Link>
      ) : null}
      {!signedIn && status === 'ready'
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
      {!signedIn ? <ErrorAlert error={status === 'ready' ? error : null} /> : null}
    </div>
  )
}

export function LandingPage() {
  const { locale, t } = useI18n()
  const { user, setUser } = useAuth()
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const pageId = pageIdOf(useMatches())
  const navId = useId()
  const lock = useRef(false)
  const skipScroll = useRef(true)
  const [theme, setTheme] = useState(readTheme)
  const [menuOpen, setMenuOpen] = useState(false)
  const [options, setOptions] = useState<OptionsState>({ status: 'loading' })
  const [pendingId, setPendingId] = useState<string | null>(null)
  const [error, setError] = useState<ErrorResponse | null>(null)
  const themeLabel = theme === 'dark' ? t('landing.theme.toLight') : t('landing.theme.toDark')
  const signedIn = user !== null
  const offers = options.status === 'ready' ? options.offers : []
  const coreOffer = offers.find((offer) => offer.role === 'core') ?? null
  const satelliteOffer = offers.find((offer) => offer.role === 'satellite') ?? null
  const tabs = pages.filter((page) => navKey(page.id) !== null)

  useEffect(() => {
    const previous = document.title
    document.title = t(titleKey(pageId))
    return () => {
      document.title = previous
    }
  }, [pageId, locale, t])

  useEffect(() => {
    if (skipScroll.current) {
      skipScroll.current = false
      return
    }
    window.scrollTo(0, 0)
  }, [pathname])

  useEffect(() => {
    setMenuOpen(false)
  }, [pathname])

  useEffect(() => {
    if (user !== null) return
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
  }, [user])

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

  const cta = { signedIn, offers, status: options.status, pendingId, error, onPress: press }

  return (
    <div className="lp" data-theme={theme}>
      <a className="lp-skip" href="#main">
        {t('landing.skip')}
      </a>
      <header className="lp-header">
        <div className="lp-bar">
          <Link
            className="lp-brand"
            to="/"
            translate="no"
            aria-current={pageId === 'home' ? 'page' : undefined}
            onClick={pageId === 'home' ? keepShownPage : undefined}
          >
            {t('landing.brand')}
          </Link>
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
            {tabs.map((page) => {
              const key = navKey(page.id)
              if (key === null) return null
              return (
                <Link
                  key={page.id}
                  to={page.path}
                  aria-current={page.id === pageId ? 'page' : undefined}
                  onClick={page.id === pageId ? keepShownPage : undefined}
                >
                  {t(key)}
                </Link>
              )
            })}
          </nav>
          <div className="lp-tools">
            <LanguageMenu />
            <button type="button" className="lp-icon-btn" aria-label={themeLabel} onClick={toggleTheme}>
              {theme === 'dark' ? <Sun aria-hidden="true" /> : <Moon aria-hidden="true" />}
            </button>
            {signedIn ? (
              <Link className="lp-header-login" to="/">
                {t('landing.openApp')}
              </Link>
            ) : (
              <Link className="lp-header-login" to="/login">
                {t('landing.logIn')}
              </Link>
            )}
          </div>
        </div>
      </header>
      <main id="main">
        {pageId === 'home' ? (
          <>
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
                    <CtaGroup slot="hero" {...cta} />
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
          </>
        ) : null}
        {pageId === 'product' ? (
          <>
            <section id="product" className="lp-section lp-band-raised">
              <div className="lp-wrap">
                <h1 className="lp-page-title">{t('landing.product.title')}</h1>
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
            <section id="features" className="lp-section lp-band-canvas">
              <div className="lp-wrap">
                <h2>{t('landing.features.title')}</h2>
                <p className="lp-lead">{t('landing.features.body')}</p>
                <div className="lp-features">
                  {features.map((feature) => (
                    <article key={feature.shot} className="lp-feature">
                      <div className="lp-feature-copy lp-stack">
                        <h3>{t(feature.title)}</h3>
                        <p>{t(feature.body)}</p>
                        <ul className="lp-feature-points">
                          {feature.points.map((key) => (
                            <li key={key}>{t(key)}</li>
                          ))}
                        </ul>
                      </div>
                      <figure className="lp-shot">
                        <img
                          src={featureShotSrc(feature.shot, locale)}
                          alt={t(feature.alt)}
                          width={1440}
                          height={900}
                          loading="lazy"
                          decoding="async"
                        />
                        <figcaption>{t(feature.caption)}</figcaption>
                      </figure>
                    </article>
                  ))}
                </div>
              </div>
            </section>
            <section id="roles" className="lp-section lp-band-raised">
              <div className="lp-wrap">
                <h2>{t('landing.roles.title')}</h2>
                <div className="lp-cards lp-cards-2">
                  <article className="lp-card lp-stack">
                    <h3>{t('landing.roles.coreTitle')}</h3>
                    <p>{t('landing.roles.coreBody')}</p>
                    {!signedIn && coreOffer !== null ? (
                      <DemoButton id="roles-core" offer={coreOffer} pendingId={pendingId} onPress={press} />
                    ) : null}
                  </article>
                  <article className="lp-card lp-stack">
                    <h3>{t('landing.roles.satelliteTitle')}</h3>
                    <p>{t('landing.roles.satelliteBody')}</p>
                    {!signedIn && satelliteOffer !== null ? (
                      <DemoButton id="roles-satellite" offer={satelliteOffer} pendingId={pendingId} onPress={press} />
                    ) : null}
                  </article>
                </div>
                {!signedIn ? (
                  <div className="lp-roles-alert">
                    <ErrorAlert error={options.status === 'ready' ? error : null} />
                  </div>
                ) : null}
              </div>
            </section>
          </>
        ) : null}
        {pageId === 'flow' ? (
          <section id="flow" className="lp-section lp-band-raised">
            <div className="lp-wrap">
              <div className="lp-narrow">
                <h1 className="lp-page-title">{t('landing.flow.title')}</h1>
                <ol className="lp-flow">
                  {steps.map((key) => (
                    <li key={key}>{t(key)}</li>
                  ))}
                </ol>
              </div>
            </div>
          </section>
        ) : null}
        {pageId === 'about' ? (
          <section id="source" className="lp-section lp-band-raised">
            <div className="lp-wrap">
              <h1 className="lp-page-title">{t('landing.about.title')}</h1>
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
        ) : null}
        <section className="lp-section lp-band-canvas">
          <div className="lp-wrap">
            <div className="lp-final">
              <div className="lp-narrow lp-stack">
                <h2>{t('landing.final.title')}</h2>
                <p className="lp-lead">{t('landing.final.body')}</p>
                <CtaGroup slot="final" {...cta} />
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
