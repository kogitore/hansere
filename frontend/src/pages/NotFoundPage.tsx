import { useI18n } from '../i18n/I18nProvider.tsx'

export function NotFoundPage() {
  const { t } = useI18n()
  return (
    <div className="page-stack">
      <h1>{t('common.notFoundTitle')}</h1>
      <p className="muted">{t('common.notFoundDetail')}</p>
    </div>
  )
}
