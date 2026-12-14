import { Button } from '@ui-sdk/react/button'
import { useI18n } from '../i18n/I18nProvider.tsx'
import { pageSizes, type PageSize } from './listQuery.ts'

export function pageCount(total: number, size: number): number {
  if (total <= 0 || size <= 0) return 0
  return Math.ceil(total / size)
}

export function Pagination({
  page,
  size,
  total,
  onPage,
  onSize,
  controlId = 'page-size',
}: {
  page: number
  size: PageSize
  total: number
  onPage: (page: number) => void
  onSize: (size: PageSize) => void
  controlId?: string
}) {
  const { t, tn } = useI18n()
  const pages = pageCount(total, size)
  const atStart = pages === 0 || page <= 1
  const atEnd = pages === 0 || page >= pages
  return (
    <nav className="pagination" aria-label={t('common.pagination.label')}>
      <div className="pager-summary">
        <p className="pager-status">{tn('common.pagination.total', total)}</p>
        {pages > 0 ? <p className="pager-status">{t('common.pagination.page', { page, pages })}</p> : null}
      </div>
      <div className="pager-controls">
        <label className="pager-size" htmlFor={controlId}>
          {t('common.pagination.pageSize')}
          <select
            id={controlId}
            value={String(size)}
            onChange={(event) => {
              const value = Number(event.target.value)
              if (value === 10 || value === 20 || value === 50) onSize(value)
            }}
          >
            {pageSizes.map((option) => (
              <option key={option} value={option}>
                {option}
              </option>
            ))}
          </select>
        </label>
        <Button disabled={atStart} onClick={() => onPage(1)}>
          {t('common.pagination.first')}
        </Button>
        <Button disabled={atStart} onClick={() => onPage(page - 1)}>
          {t('common.pagination.previous')}
        </Button>
        <Button disabled={atEnd} onClick={() => onPage(page + 1)}>
          {t('common.pagination.next')}
        </Button>
        <Button disabled={atEnd} onClick={() => onPage(pages)}>
          {t('common.pagination.last')}
        </Button>
      </div>
    </nav>
  )
}

export function ListPager({
  ready,
  page,
  size,
  total,
  onPage,
  onSize,
  controlId,
}: {
  ready: boolean
  page: number
  size: PageSize
  total: number
  onPage: (page: number) => void
  onSize: (size: PageSize) => void
  controlId?: string
}) {
  if (!ready) return null
  return <Pagination page={page} size={size} total={total} onPage={onPage} onSize={onSize} controlId={controlId} />
}
