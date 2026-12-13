import { Shimmer, Skeleton } from '../thinking/index.ts'
import { useI18n } from '../i18n/I18nProvider.tsx'

export function RouteFallback() {
  const { t } = useI18n()
  return (
    <div className="page-stack">
      <div className="thinking-placeholder">
        <Shimmer />
        <Skeleton />
        <Skeleton />
        <Skeleton />
      </div>
      <p className="loading-state" role="status">
        {t('common.loadingPage')}
      </p>
    </div>
  )
}
