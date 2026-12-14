import { useCallback, useEffect, useRef, useState, type FocusEvent, type KeyboardEvent, type PointerEvent } from 'react'
import { Link, useLocation } from 'react-router'
import { LanguageMenu } from '../components/LanguageSwitcher.tsx'
import { useI18n } from '../i18n/I18nProvider.tsx'
import { AccountMenu } from './AccountMenu.tsx'
import { useCurrentUser } from './AuthProvider.tsx'
import { MobileNav } from './MobileNav.tsx'
import { navTiming } from './navTiming.ts'
import { activeItem, activeLeaf, navTree, type NavItem, type NavLeaf, type NavSection } from './navTree.ts'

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
  openedByHover,
  active,
  currentLeaf,
  onOpen,
  onClose,
  onEscape,
  onPin,
  onHoverEnter,
  onHoverLeave,
}: {
  item: Extract<NavItem, { kind: 'menu' }>
  open: boolean
  openedByHover: boolean
  active: boolean
  currentLeaf: NavLeaf | undefined
  onOpen: () => void
  onClose: () => void
  onEscape: () => void
  onPin: () => void
  onHoverEnter: () => void
  onHoverLeave: () => void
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
      onEscape()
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

  function onPointerEnter(event: PointerEvent<HTMLLIElement>) {
    if (event.pointerType === 'mouse') onHoverEnter()
  }

  function onPointerLeave(event: PointerEvent<HTMLLIElement>) {
    if (event.pointerType === 'mouse') onHoverLeave()
  }

  function onButtonClick() {
    if (!open) onOpen()
    else if (openedByHover) onPin()
    else onClose()
  }

  return (
    <li
      ref={rootRef}
      className="topnav-item"
      onBlur={onBlur}
      onKeyDown={onKeyDown}
      onPointerEnter={onPointerEnter}
      onPointerLeave={onPointerLeave}
    >
      <button
        ref={buttonRef}
        type="button"
        className={active ? 'topnav-button is-active' : 'topnav-button'}
        aria-expanded={open}
        aria-controls={panelId}
        id={buttonId}
        onClick={onButtonClick}
      >
        {t(item.label)}
      </button>
      {open ? (
        <div ref={panelRef} id={panelId} className="topnav-panel">
          {item.sections.map((section) => (
            <Section key={section.label} section={section} currentLeaf={currentLeaf} onNavigate={onClose} />
          ))}
        </div>
      ) : null}
    </li>
  )
}

function Section({ section, currentLeaf, onNavigate }: { section: NavSection; currentLeaf: NavLeaf | undefined; onNavigate: () => void }) {
  const { t } = useI18n()
  return (
    <section>
      <p className="topnav-section-title">{t(section.label)}</p>
      <ul>
        {section.links.map((link) => (
          <li key={link.to}>
            <Link
              to={link.to}
              className={linkClass(currentLeaf === link)}
              aria-current={currentLeaf === link ? 'page' : undefined}
              onClick={onNavigate}
            >
              {t(link.label)}
            </Link>
          </li>
        ))}
      </ul>
    </section>
  )
}

export function TopNav() {
  const { pathname } = useLocation()
  const user = useCurrentUser()
  const { t } = useI18n()
  const items = navTree[user.role]
  const current = activeItem(items, pathname)
  const currentLeaf = activeLeaf(items, pathname)
  const [menu, setMenu] = useState<{ id: string; byHover: boolean } | null>(null)
  const openId = menu?.id ?? null
  const navRef = useRef<HTMLElement>(null)
  const timer = useRef<number | null>(null)
  const pointerIn = useRef<string | null>(null)
  const suppressed = useRef<string | null>(null)

  const clearTimer = useCallback(() => {
    if (timer.current === null) return
    window.clearTimeout(timer.current)
    timer.current = null
  }, [])

  function schedule(delay: number, run: () => void) {
    clearTimer()
    timer.current = window.setTimeout(() => {
      timer.current = null
      run()
    }, delay)
  }

  useEffect(() => clearTimer, [clearTimer])

  useEffect(() => {
    clearTimer()
  }, [pathname, clearTimer])

  useEffect(() => {
    if (openId === null) return
    function onMouseDown(event: MouseEvent) {
      const nav = navRef.current
      const openItem = nav?.querySelector(`#topnav-${openId}-button`)?.closest('.topnav-item')
      if (openItem && event.target instanceof Node && openItem.contains(event.target)) return
      setMenu(null)
    }
    document.addEventListener('mousedown', onMouseDown)
    return () => document.removeEventListener('mousedown', onMouseDown)
  }, [openId])

  function closeMenu(id: string) {
    setMenu((currentMenu) => (currentMenu?.id === id ? null : currentMenu))
  }

  function openMenu(id: string) {
    clearTimer()
    setMenu({ id, byHover: false })
  }

  function escapeMenu(id: string) {
    clearTimer()
    if (pointerIn.current === id) suppressed.current = id
    closeMenu(id)
  }

  function hoverEnter(id: string) {
    pointerIn.current = id
    clearTimer()
    if (suppressed.current === id || openId === id) return
    schedule(openId === null ? navTiming.openDelayMs : navTiming.switchDelayMs, () => setMenu({ id, byHover: true }))
  }

  function hoverLeave(id: string) {
    if (pointerIn.current === id) pointerIn.current = null
    if (suppressed.current === id) suppressed.current = null
    clearTimer()
    if (openId === null) return
    const closing = openId
    schedule(navTiming.closeDelayMs, () => closeMenu(closing))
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
      <p className="brand" title={t('common.appName')}>{t('common.appName')}</p>
      <nav ref={navRef} aria-label={t('nav.primary')} className="topnav" onKeyDown={onNavKeyDown}>
        <ul>
          {items.map((item) => item.kind === 'link' ? (
            <li key={item.id} className="topnav-item">
              <Link
                to={item.leaf.to}
                className={linkClass(currentLeaf === item.leaf)}
                aria-current={currentLeaf === item.leaf ? 'page' : undefined}
              >
                {t(item.leaf.label)}
              </Link>
            </li>
          ) : (
            <MenuItem
              key={item.id}
              item={item}
              open={openId === item.id}
              openedByHover={openId === item.id && menu?.byHover === true}
              active={current?.id === item.id}
              currentLeaf={currentLeaf}
              onOpen={() => openMenu(item.id)}
              onClose={() => closeMenu(item.id)}
              onEscape={() => escapeMenu(item.id)}
              onPin={() => setMenu({ id: item.id, byHover: false })}
              onHoverEnter={() => hoverEnter(item.id)}
              onHoverLeave={() => hoverLeave(item.id)}
            />
          ))}
        </ul>
      </nav>
      <div className="topbar-tools">
        <LanguageMenu />
        <AccountMenu />
      </div>
    </header>
  )
}
