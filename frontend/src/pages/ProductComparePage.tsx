import { useEffect, type ReactNode } from 'react'
import { useParams } from 'react-router'
import { client, type SupplierComparison, type components } from '../api/client.ts'
import { useApi } from '../components/apiQuery.ts'
import { DataTable } from '../components/DataTable.tsx'
import { EmptyState } from '../components/EmptyState.tsx'
import { Money } from '../components/Money.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import { ProductLink } from '../components/ProductLink.tsx'
import { QueryGate } from '../components/QueryGate.tsx'
import type { MessageKey } from '../i18n/catalog.ts'
import { useI18n } from '../i18n/I18nProvider.tsx'
import { tn } from '../i18n/runtime.ts'
import { ThinkingSteps, comparisonSteps, useThinking } from '../thinking/index.ts'

function daysText(value: number | null, quantity: (value: number) => string): string {
  return value === null ? '—' : quantity(value)
}

function transitText(days: number | null, name: string | null, quantity: (value: number) => string): string {
  const label = daysText(days, quantity)
  if (name === null) return label
  return `${label} ${name}`
}

type ComparisonRow = SupplierComparison['rows'][number]
type ComparedKey = keyof components['schemas']['ComparisonBest']

const comparedColumns: { key: ComparedKey; label: MessageKey }[] = [
  { key: 'unit_price', label: 'compare.column.unitPrice' },
  { key: 'landed_unit_price', label: 'compare.column.landedUnitPrice' },
  { key: 'fastest_transit_days', label: 'compare.column.fastestTransit' },
  { key: 'quoted_lead_time_days', label: 'compare.column.quotedLeadTime' },
  { key: 'fastest_delivery_days', label: 'compare.column.fastestDelivery' },
  { key: 'earliest_delivery_date', label: 'compare.column.earliestDelivery' },
  { key: 'stability_score', label: 'compare.column.stability' },
  { key: 'composite', label: 'compare.column.composite' },
]

function columnHeading(label: string, count: number): string {
  if (count < 2) return label
  return tn('compare.table.tie', count, { label })
}

function MarkedTd({ ids, supplierId, children }: { ids: readonly number[]; supplierId: number; children: ReactNode }) {
  const { t } = useI18n()
  const marked = ids.includes(supplierId)
  const tied = marked && ids.length > 1
  let className: string | undefined
  if (tied) className = 'is-tie'
  else if (marked) className = 'is-best'
  return (
    <td className={className}>
      {children}
      {tied ? <span className="cell-flag">{t('compare.flag.tie')}</span> : null}
      {marked && !tied ? <span className="cell-flag">{t('compare.flag.best')}</span> : null}
    </td>
  )
}

function ComparisonBody({ comparison }: { comparison: SupplierComparison }) {
  const { t, fmt } = useI18n()
  if (comparison.rows.length === 0) return <EmptyState title={t('compare.empty')} />
  const best = comparison.best
  function cellValue(row: ComparisonRow, key: ComparedKey): ReactNode {
    if (key === 'unit_price') return <Money value={row.unit_price} />
    if (key === 'landed_unit_price') return <Money value={row.landed_unit_price} />
    if (key === 'fastest_transit_days') return transitText(row.fastest_transit_days, row.shipping_method_name, fmt.quantity)
    if (key === 'quoted_lead_time_days') return fmt.quantity(row.quoted_lead_time_days)
    if (key === 'fastest_delivery_days') return daysText(row.fastest_delivery_days, fmt.quantity)
    if (key === 'earliest_delivery_date') return fmt.date(row.earliest_delivery_date)
    if (key === 'stability_score') return row.stability_score
    return row.composite
  }
  return (
    <>
      <DataTable caption={t('compare.caption')}>
        <thead>
          <tr>
            <th scope="col">{t('compare.column.supplier')}</th>
            {comparedColumns.map((column) => (
              <th key={column.key} scope="col">
                {columnHeading(t(column.label), best[column.key].length)}
              </th>
            ))}
            <th scope="col">{t('compare.column.minOrder')}</th>
            <th scope="col">{t('compare.column.history')}</th>
          </tr>
        </thead>
        <tbody>
          {comparison.rows.map((row) => (
            <tr key={row.supplier_id}>
              <td>{t('common.codeName', { code: row.supplier_code, name: row.supplier_name })}</td>
              {comparedColumns.map((column) => (
                <MarkedTd key={column.key} ids={best[column.key]} supplierId={row.supplier_id}>
                  {cellValue(row, column.key)}
                </MarkedTd>
              ))}
              <td>{fmt.quantity(row.min_order_qty)}</td>
              <td>{fmt.quantity(row.history_sample_size)}</td>
            </tr>
          ))}
        </tbody>
      </DataTable>
      <p className="compare-legend">{t('compare.legend')}</p>
    </>
  )
}

export function ProductComparePage() {
  const { t } = useI18n()
  const params = useParams()
  const productId = Number(params.id)
  const valid = Number.isInteger(productId) && productId > 0
  const comparison = useApi((signal) => {
    if (!valid) {
      return Promise.resolve({
        error: { code: 'not_found', message: t('compare.missing') },
        response: new Response(null, { status: 404 }),
      })
    }
    return client.GET('/api/products/{product_id}/supplier-comparison', {
      params: { path: { product_id: productId } },
      signal,
    })
  }, [productId])
  const thinking = useThinking()

  useEffect(() => {
    if (comparison.status !== 'ready' || comparison.data === null) return
    const data = comparison.data
    void thinking.run(comparisonSteps({ supplierCount: data.rows.length }), async () => data)
  }, [comparison.data, comparison.status, thinking.run])

  return (
    <div className="page-stack">
      <PageHeader title={t('compare.title')} back={{ label: t('products.list.title'), to: '/products' }} />
      {thinking.steps.length > 0 ? <ThinkingSteps steps={thinking.steps} /> : null}
      <QueryGate query={comparison} loading={t('compare.loading')}>
        {(data) => (
          <>
            <div className="compare-heading">
              <ProductLink productId={productId}>{data.product_sku}</ProductLink>
              <span>{data.product_name}</span>
            </div>
            <ComparisonBody comparison={data} />
          </>
        )}
      </QueryGate>
    </div>
  )
}
