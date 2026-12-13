import { Link } from 'react-router'
import { PageHeader } from '../components/PageHeader.tsx'
import { useI18n } from '../i18n/I18nProvider.tsx'

export function ReportsPage() {
  const { t } = useI18n()
  return (
    <div className="page-stack">
      <PageHeader title={t('reports.index.title')} />
      <Link to="/reports/supplier-ranking">{t('reports.index.ranking')}</Link>
      <Link to="/reports/on-time-trend">{t('reports.index.onTime')}</Link>
      <Link to="/reports/lead-time">{t('reports.index.leadTime')}</Link>
      <Link to="/reports/open-po-aging">{t('reports.index.aging')}</Link>
      <Link to="/reports/spend">{t('reports.index.spend')}</Link>
    </div>
  )
}
