import { Menu, MenuCheckboxItem, MenuContent, MenuItem, MenuItemIndicator, MenuSeparator, MenuTrigger } from '@ui-sdk/react/menu'
import { useId } from 'react'
import { useNavigate } from 'react-router'
import { client } from '../api/client.ts'
import { useI18n } from '../i18n/I18nProvider.tsx'
import { useThinkingSwitch } from '../thinking/index.ts'
import { useAuth, useCurrentUser } from './AuthProvider.tsx'

export function useLogout() {
  const navigate = useNavigate()
  const { setUser } = useAuth()
  return async () => {
    await client.POST('/api/auth/logout')
    setUser(null)
    navigate('/login')
  }
}

function useRoleLabel() {
  const user = useCurrentUser()
  const { t } = useI18n()
  return t(user.role === 'satellite' ? 'enums.userRole.satellite' : 'enums.userRole.core')
}

export function RoleBadge() {
  return <span className="badge role-badge">{useRoleLabel()}</span>
}

export function GuestBadge() {
  const { t } = useI18n()
  return <span className="badge guest-badge">{t('common.guest')}</span>
}

function ThinkingMenuItem() {
  const { t } = useI18n()
  const { checked, forced, setChecked } = useThinkingSwitch()
  const noteId = useId()
  return (
    <>
      <MenuCheckboxItem
        value="thinking"
        checked={checked}
        disabled={forced}
        aria-describedby={forced ? noteId : undefined}
        onCheckedChange={setChecked}
      >
        <MenuItemIndicator />
        {t('common.thinkingAnimation')}
      </MenuCheckboxItem>
      {forced ? (
        <p id={noteId} className="account-menu-note">
          {t('common.thinkingOffBySystem')}
        </p>
      ) : null}
    </>
  )
}

export function AccountMenu() {
  const user = useCurrentUser()
  const { t } = useI18n()
  const logout = useLogout()
  const role = useRoleLabel()
  const label = t('common.accountLabel', { name: user.display_name, role })
  return (
    <Menu>
      <MenuTrigger
        className="account-button"
        title={user.display_name}
        aria-label={user.is_guest ? t('common.accountLabel', { name: label, role: t('common.guest') }) : label}
      >
        <span className="account-name">{user.display_name}</span>
        <RoleBadge />
        {user.is_guest ? <GuestBadge /> : null}
      </MenuTrigger>
      <MenuContent align="end" className="account-menu">
        <div role="presentation" className="account-menu-header">
          <p className="account-menu-name">{user.display_name}</p>
          {user.supplier_name === null ? null : <p className="account-menu-org">{user.supplier_name}</p>}
          {user.is_guest ? <GuestBadge /> : null}
        </div>
        <MenuSeparator />
        <ThinkingMenuItem />
        <MenuSeparator />
        <MenuItem value="logout" onSelect={() => void logout()}>
          {t('common.logOut')}
        </MenuItem>
      </MenuContent>
    </Menu>
  )
}
