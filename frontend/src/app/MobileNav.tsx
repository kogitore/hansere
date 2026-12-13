import { Button } from '@ui-sdk/react/button'
import { useEffect, useRef, useState } from 'react'
import { NavLink, useLocation, useNavigate } from 'react-router'
import { client } from '../api/client.ts'
import { LanguageSwitcher } from '../components/LanguageSwitcher.tsx'
import { useI18n } from '../i18n/I18nProvider.tsx'
import { useAuth, useCurrentUser } from './AuthProvider.tsx'
import { navTree, showSectionLabel, type NavItem, type NavSection } from './navTree.ts'

function linkClass(isActive: boolean) {
  return isActive ? 'nav-link is-active' : 'nav-link'
}

function focusableItems(drawer: HTMLElement) {
  const selector = [
    'a[href]',
    'button:not([disabled])',
    'input:not([disabled]):not([type="hidden"])',
    'select:not([disabled])',
    'textarea:not([disabled])',
    'summary',
    '[tabindex]:not([tabindex="-1"])',
  ].join(', ')
  return Array.from(drawer.querySelectorAll<HTMLElement>(selector)).filter((node) => {
    if (node.getAttribute('aria-hidden') === 'true') return false
    return node.closest('[aria-hidden="true"]') === null
  })
}

function DrawerSection({
  item,
  section,
  onNavigate,
}: {
  item: Extract<NavItem, { kind: 'menu' }>
  section: NavSection
  onNavigate: () => void
}) {
  const { t } = useI18n()
  return (
    <section>
      {showSectionLabel(item.label, section.label) ? (
        <p className="drawer-section-title">{t(section.label)}</p>
      ) : null}
      <ul>
        {section.links.map((link) => (
          <li key={link.to}>
            <NavLink
              to={link.to}
              end={link.end}
              className={({ isActive }) => linkClass(isActive)}
              onClick={onNavigate}
            >
              {t(link.label)}
            </NavLink>
          </li>
        ))}
      </ul>
    </section>
  )
}

function DrawerItems({ items, onNavigate }: { items: NavItem[]; onNavigate: () => void }) {
  const { t } = useI18n()
  return (
    <ul>
      {items.map((item) => item.kind === 'link' ? (
        <li key={item.id}>
          <NavLink
            to={item.leaf.to}
            end={item.leaf.end}
            className={({ isActive }) => linkClass(isActive)}
            onClick={onNavigate}
          >
            {t(item.leaf.label)}
          </NavLink>
        </li>
      ) : (
        <li key={item.id}>
          <h2 className="drawer-menu-title">{t(item.label)}</h2>
          {item.sections.map((section) => (
            <DrawerSection key={section.label} item={item} section={section} onNavigate={onNavigate} />
          ))}
        </li>
      ))}
    </ul>
  )
}

export function MobileNav() {
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const user = useCurrentUser()
  const { setUser } = useAuth()
  const { t } = useI18n()
  const [open, setOpen] = useState(false)
  const buttonRef = useRef<HTMLButtonElement>(null)
  const drawerRef = useRef<HTMLDivElement>(null)
  const pathnameRef = useRef(pathname)
  const items = navTree[user.role]

  function close() {
    setOpen(false)
    buttonRef.current?.focus()
  }

  useEffect(() => {
    if (pathnameRef.current === pathname) return
    pathnameRef.current = pathname
    setOpen(false)
  }, [pathname])

  useEffect(() => {
    if (!open) return
    const link = drawerRef.current?.querySelector('a')
    if (link instanceof HTMLElement) link.focus()
  }, [open])

  useEffect(() => {
    if (!open) return
    function onKeyDown(event: KeyboardEvent) {
      const drawer = drawerRef.current
      if (drawer === null) return
      if (event.key === 'Escape') {
        event.preventDefault()
        setOpen(false)
        buttonRef.current?.focus()
        return
      }
      if (event.key !== 'Tab') return
      const focusable = focusableItems(drawer)
      if (focusable.length === 0) return
      const first = focusable[0]
      const last = focusable[focusable.length - 1]
      const active = document.activeElement
      if (!(active instanceof HTMLElement) || !drawer.contains(active)) {
        event.preventDefault()
        ;(event.shiftKey ? last : first).focus()
        return
      }
      if (event.shiftKey && active === first) {
        event.preventDefault()
        last.focus()
        return
      }
      if (!event.shiftKey && active === last) {
        event.preventDefault()
        first.focus()
      }
    }
    document.addEventListener('keydown', onKeyDown, true)
    return () => document.removeEventListener('keydown', onKeyDown, true)
  }, [open])

  async function logout() {
    await client.POST('/api/auth/logout')
    setUser(null)
    navigate('/login')
  }

  return (
    <>
      <button
        ref={buttonRef}
        type="button"
        className="mobile-menu-button"
        aria-expanded={open}
        aria-controls="mobile-drawer"
        aria-label={t('nav.openMenu')}
        onClick={() => (open ? close() : setOpen(true))}
      >
        {t('nav.openMenu')}
      </button>
      {open ? (
        <>
          <div className="drawer-backdrop" onClick={close} />
          <div
            ref={drawerRef}
            id="mobile-drawer"
            className="drawer"
            role="dialog"
            aria-modal="true"
            aria-label={t('nav.primary')}
          >
            <button type="button" className="drawer-close" aria-label={t('nav.closeMenu')} onClick={close}>
              {t('nav.closeMenu')}
            </button>
            <nav aria-label={t('nav.primary')}>
              <DrawerItems items={items} onNavigate={close} />
            </nav>
            <div className="drawer-account">
              <LanguageSwitcher />
              <p className="user-name">{user.display_name}</p>
              <span className="badge role-badge">
                {t(user.role === 'satellite' ? 'enums.userRole.satellite' : 'enums.userRole.core')}
              </span>
              <Button onClick={() => void logout()}>{t('common.logOut')}</Button>
            </div>
          </div>
        </>
      ) : null}
    </>
  )
}
