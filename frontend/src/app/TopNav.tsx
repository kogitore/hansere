import { Button } from '@ui-sdk/react/button'
import { useEffect, useRef, useState, type FocusEvent, type KeyboardEvent } from 'react'
import { NavLink, useLocation, useNavigate } from 'react-router'
import { client } from '../api/client.ts'
import { LanguageSwitcher } from '../components/LanguageSwitcher.tsx'
import { useI18n } from '../i18n/I18nProvider.tsx'
import { useAuth, useCurrentUser } from './AuthProvider.tsx'
import { MobileNav } from './MobileNav.tsx'
import { activeItem, navTree, type NavItem, type NavSection } from './navTree.ts'

function linkClass(isActive: boolean) {
  return isActive ? 'nav-link is-active' : 'nav-link'
}

function panelLinks(panel: HTMLDivElement | null) {
  if (panel === null) return []
  return Array.from(panel.querySelectorAll('a'))
}

function MenuItem({
  item,
  open,
  active,
  onOpen,
  onClose,
}: {
  item: Extract<NavItem, { kind: 'menu' }>
  open: boolean
  active: boolean
  onOpen: () => void
  onClose: () => void
}) {
  const { t } = useI18n()
  const rootRef = useRef<HTMLLIElement>(null)
  const buttonRef = useRef<HTMLButtonElement>(null)
  const panelRef = useRef<HTMLDivElement>(null)
  const focusFirst = useRef(false)
  const buttonId = `topnav-${item.id}-button`
  const panelId = `topnav-${item.id}-panel`

  useEffect(() => {
    if (!open || !focusFirst.current) return
    focusFirst.current = false
    panelLinks(panelRef.current)[0]?.focus()
  }, [open])

  function onBlur(event: FocusEvent<HTMLLIElement>) {
    if (!open) return
    const next = event.relatedTarget
    if (next instanceof Node && event.currentTarget.contains(next)) return
    const current = document.activeElement
    if (current instanceof Node && event.currentTarget.contains(current)) return
    onClose()
  }

  function onKeyDown(event: KeyboardEvent<HTMLLIElement>) {
    if (event.key === 'Escape') {
      if (!open) return
      event.preventDefault()
      onClose()
      buttonRef.current?.focus()
      return
    }
    const target = event.target
    if (target === buttonRef.current && event.key === 'ArrowDown') {
      event.preventDefault()
      if (open) {
        panelLinks(panelRef.current)[0]?.focus()
        return
      }
      focusFirst.current = true
      onOpen()
      return
    }
    if (!(target instanceof HTMLAnchorElement) || panelRef.current === null || !panelRef.current.contains(target)) return
    const links = panelLinks(panelRef.current)
    const index = links.indexOf(target)
    if (index < 0) return
    if (event.key === 'ArrowDown') {
      event.preventDefault()
      links[(index + 1) % links.length]?.focus()
    } else if (event.key === 'ArrowUp') {
      event.preventDefault()
      links[(index - 1 + links.length) % links.length]?.focus()
    } else if (event.key === 'Home') {
      event.preventDefault()
      links[0]?.focus()
    } else if (event.key === 'End') {
      event.preventDefault()
      links[links.length - 1]?.focus()
    }
  }

  return (
    <li ref={rootRef} className="topnav-item" onBlur={onBlur} onKeyDown={onKeyDown}>
      <button
        ref={buttonRef}
        type="button"
        className={active ? 'topnav-button is-active' : 'topnav-button'}
        aria-expanded={open}
        aria-controls={panelId}
        id={buttonId}
        onClick={() => (open ? onClose() : onOpen())}
      >
        {t(item.label)}
      </button>
      {open ? (
        <div ref={panelRef} id={panelId} className="topnav-panel">
          {item.sections.map((section) => (
            <Section key={section.label} section={section} onNavigate={onClose} />
          ))}
        </div>
      ) : null}
    </li>
  )
}

function Section({ section, onNavigate }: { section: NavSection; onNavigate: () => void }) {
  const { t } = useI18n()
  return (
    <section>
      <p className="topnav-section-title">{t(section.label)}</p>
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

export function TopNav() {
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const user = useCurrentUser()
  const { setUser } = useAuth()
  const { t } = useI18n()
  const items = navTree[user.role]
  const current = activeItem(items, pathname)
  const [openId, setOpenId] = useState<string | null>(null)
  const navRef = useRef<HTMLElement>(null)

  useEffect(() => {
    if (openId === null) return
    function onMouseDown(event: MouseEvent) {
      const nav = navRef.current
      const openItem = nav?.querySelector(`#topnav-${openId}-button`)?.closest('.topnav-item')
      if (openItem && event.target instanceof Node && openItem.contains(event.target)) return
      setOpenId(null)
    }
    document.addEventListener('mousedown', onMouseDown)
    return () => document.removeEventListener('mousedown', onMouseDown)
  }, [openId])

  async function logout() {
    await client.POST('/api/auth/logout')
    setUser(null)
    navigate('/login')
  }

  function onNavKeyDown(event: KeyboardEvent<HTMLElement>) {
    if (event.key !== 'ArrowRight' && event.key !== 'ArrowLeft') return
    const target = event.target
    if (!(target instanceof HTMLButtonElement) || !target.classList.contains('topnav-button')) return
    const buttons = Array.from(event.currentTarget.querySelectorAll<HTMLButtonElement>('button.topnav-button'))
    const index = buttons.indexOf(target)
    if (index < 0) return
    const nextIndex = event.key === 'ArrowRight' ? index + 1 : index - 1
    const next = buttons[nextIndex]
    if (next === undefined) return
    event.preventDefault()
    next.focus()
  }

  return (
    <header className="topbar">
      <MobileNav />
      <p className="brand">{t('common.appName')}</p>
      <nav ref={navRef} aria-label={t('nav.primary')} className="topnav" onKeyDown={onNavKeyDown}>
        <ul>
          {items.map((item) => item.kind === 'link' ? (
            <li key={item.id} className="topnav-item">
              <NavLink
                to={item.leaf.to}
                end={item.leaf.end}
                className={({ isActive }) => linkClass(isActive)}
              >
                {t(item.leaf.label)}
              </NavLink>
            </li>
          ) : (
            <MenuItem
              key={item.id}
              item={item}
              open={openId === item.id}
              active={current?.id === item.id}
              onOpen={() => setOpenId(item.id)}
              onClose={() => setOpenId((currentId) => (currentId === item.id ? null : currentId))}
            />
          ))}
        </ul>
      </nav>
      <div className="topbar-tools">
        <LanguageSwitcher />
        <p className="user-name">{user.display_name}</p>
        <span className="badge role-badge">
          {t(user.role === 'satellite' ? 'enums.userRole.satellite' : 'enums.userRole.core')}
        </span>
        <Button onClick={() => void logout()}>{t('common.logOut')}</Button>
      </div>
    </header>
  )
}
