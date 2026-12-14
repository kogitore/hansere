import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { useI18n } from '../i18n/I18nProvider.tsx'

export function PageHeader({
  title,
  actions,
  back,
}: {
  title: string
  actions?: ReactNode
  back?: { label: string; to: string }
}) {
  const { t } = useI18n()
  return (
    <div className="page-header">
      <div className="page-heading">
        {back ? (
          <Link className="back-link" to={back.to}>
            {t('common.backTo', { label: back.label })}
          </Link>
        ) : null}
        <h1>{title}</h1>
      </div>
      {actions ? <div className="page-actions">{actions}</div> : null}
    </div>
  )
}
