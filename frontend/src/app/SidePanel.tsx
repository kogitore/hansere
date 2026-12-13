import { Button } from '@ui-sdk/react/button'
import { NavLink, useLocation, useNavigate } from 'react-router'
import { useI18n } from '../i18n/I18nProvider.tsx'
import { useCurrentUser } from './AuthProvider.tsx'
import { activeItem, navTree, type NavItem, type NavSection } from './navTree.ts'
import { useSidebarCollapsed } from './useSidebarCollapsed.ts'

const chevronRight = 'M5 3 L11 8 L5 13'
const chevronLeft = 'M11 3 L5 8 L11 13'

function SidebarChevron({ direction }: { direction: 'left' | 'right' }) {
  return (
    <svg className="sidepanel-toggle-icon" viewBox="0 0 16 16" aria-hidden="true" focusable="false">
      <path d={direction === 'right' ? chevronRight : chevronLeft} />
    </svg>
  )
}

function linkClass(isActive: boolean) {
  return isActive ? 'nav-link is-active' : 'nav-link'
}

function sectionsFor(items: NavItem[], pathname: string): NavSection[] {
  const current = activeItem(items, pathname)
  if (current?.kind === 'menu') return current.sections
  for (const item of items) {
    if (item.kind === 'menu') return item.sections
  }
  return []
}

export function SidePanel() {
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const user = useCurrentUser()
  const { t } = useI18n()
  const [collapsed, setCollapsed] = useSidebarCollapsed()
  const items = navTree[user.role]
  const sections = sectionsFor(items, pathname)
  const toggleLabel = t(collapsed ? 'nav.expandSidebar' : 'nav.collapseSidebar')

  return (
    <aside className={collapsed ? 'sidepanel is-collapsed' : 'sidepanel'}>
      <button
        type="button"
        className="sidepanel-toggle"
        aria-expanded={!collapsed}
        aria-controls="sidepanel-body"
        aria-label={toggleLabel}
        title={toggleLabel}
        onClick={() => setCollapsed(!collapsed)}
      >
        <SidebarChevron direction={collapsed ? 'right' : 'left'} />
        {collapsed ? null : toggleLabel}
      </button>
      {collapsed ? null : (
        <div id="sidepanel-body" className="sidepanel-body">
          <nav aria-label={t('nav.section')} className="sidepanel-nav">
            {sections.map((section) => (
              <section key={section.label} className="sidepanel-section">
                <p className="sidepanel-section-title">{t(section.label)}</p>
                <ul>
                  {section.links.map((link) => (
                    <li key={link.to}>
                      <NavLink
                        to={link.to}
                        end={link.end}
                        className={({ isActive }) => linkClass(isActive)}
                      >
                        {t(link.label)}
                      </NavLink>
                    </li>
                  ))}
                </ul>
              </section>
            ))}
          </nav>
          {user.role === 'core' ? (
            <Button className="nav-action" data-variant="solid" onClick={() => navigate('/purchase-orders/new')}>
              {t('common.newPurchaseOrder')}
            </Button>
          ) : null}
        </div>
      )}
    </aside>
  )
}
