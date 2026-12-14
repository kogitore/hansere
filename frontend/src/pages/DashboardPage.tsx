import type { ReactNode } from 'react'
import { client, type InventoryItem } from '../api/client.ts'
import { useApi, type ApiState } from '../components/apiQuery.ts'
import { itemState } from '../components/listQuery.ts'
import { MovementBadge } from '../components/badges.tsx'
import { DataTable } from '../components/DataTable.tsx'
import { EmptyState } from '../components/EmptyState.tsx'
import { ErrorAlert } from '../components/ErrorAlert.tsx'
import { formatDateTime, formatQuantity, formatSignedQuantity, textOrDash } from '../components/format.ts'
import { LoadingState } from '../components/LoadingState.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import { ProductLink } from '../components/ProductLink.tsx'
import { useI18n } from '../i18n/I18nProvider.tsx'
import { t } from '../i18n/runtime.ts'
import {
  Reveal,
  ThinkingPlaceholder,
  ThinkingSteps,
  dashboardSteps,
  thinkingEnabled,
  useStagedContent,
} from '../thinking/index.ts'

const previewLimit = 5

export function DashboardPage() {
  const { t: translate, fmt } = useI18n()
  const openOrders = useApi(
    (signal) =>
      client.GET('/api/purchase-orders', {
        params: { query: { status: ['submitted', 'partially_received'], limit: previewLimit, offset: 0 } },
        signal,
      }),
    [],
  )
  const draftOrders = useApi(
    (signal) =>
      client.GET('/api/purchase-orders', {
        params: { query: { status: ['draft'], limit: previewLimit, offset: 0 } },
        signal,
      }),
    [],
  )
  const below = useApi(
    (signal) =>
      client.GET('/api/inventory', {
        params: { query: { below_reorder: true, limit: previewLimit, offset: 0 } },
        signal,
      }),
    [],
  )
  const receipts = useApi(
    (signal) => client.GET('/api/goods-receipts', { params: { query: { limit: previewLimit, offset: 0 } }, signal }),
    [],
  )
  const movements = useApi(
    (signal) => client.GET('/api/inventory/movements', { params: { query: { limit: previewLimit, offset: 0 } }, signal }),
    [],
  )
  const openRows = itemState(openOrders)
  const belowRows = itemState(below)
  const receiptRows = itemState(receipts)
  const movementRows = itemState(movements)
  const queries = [openOrders, draftOrders, below, receipts, movements]
  const failed = queries.some((query) => query.status === 'error')
  const pending = queries.some((query) => query.status === 'loading')
  const staged = useStagedContent(
    openRows.data !== null && belowRows.data !== null && receiptRows.data !== null && movementRows.data !== null
      ? dashboardSteps({
          orders: openRows.data,
          belowReorder: belowRows.data,
          receipts: receiptRows.data,
          movements: movementRows.data,
        })
      : null,
  )
  const hold = thinkingEnabled() && !failed && (pending || staged.hold)

  return (
    <div className="page-stack">
      <PageHeader title={translate('dashboard.title')} />
      {staged.steps.length > 0 ? <ThinkingSteps steps={staged.steps} /> : null}
      <div className="card-grid">
        <Metric
          label={translate('dashboard.openOrders')}
          value={openOrders.status === 'ready' && openOrders.data !== null ? fmt.quantity(openOrders.data.total) : null}
          query={openRows}
          loading={translate('dashboard.openLoading')}
          note={translate('dashboard.openNote')}
          hold={hold}
        />
        <Metric
          label={translate('dashboard.draftOrders')}
          value={draftOrders.status === 'ready' && draftOrders.data !== null ? fmt.quantity(draftOrders.data.total) : null}
          query={itemState(draftOrders)}
          loading={translate('dashboard.draftLoading')}
          note={translate('dashboard.draftNote')}
          hold={hold}
        />
        <section className="card" aria-label={translate('dashboard.belowReorder')}>
          <h2>{translate('dashboard.belowReorder')}</h2>
          <CardBody query={belowRows} loading={translate('dashboard.belowLoading')} hold={hold}>
            {(rows) => (
              <>
                <p className="metric">{fmt.quantity(below.data?.total ?? 0)}</p>
                <p className="card-note">{translate('dashboard.belowNote')}</p>
                {rows.length === 0 ? <p className="muted">{translate('dashboard.belowEmpty')}</p> : null}
                {rows.length > 0 ? (
                  <ul className="reorder-list">
                    {rows.map((item) => (
                      <li key={`${item.product_id}-${item.warehouse_id}`}>{reorderLine(item)}</li>
                    ))}
                  </ul>
                ) : null}
              </>
            )}
          </CardBody>
        </section>
      </div>
      <section className="section-block">
        <h2>{translate('dashboard.receiptsTitle')}</h2>
        <CardBody query={receiptRows} loading={translate('dashboard.receiptsLoading')} hold={hold}>
          {(rows) =>
            rows.length === 0 ? (
              <EmptyState title={translate('dashboard.receiptsEmpty')} />
            ) : (
              <DataTable caption={translate('dashboard.receiptsCaption')}>
                <thead>
                  <tr>
                    <th scope="col">{translate('dashboard.columnReceipt')}</th>
                    <th scope="col">{translate('dashboard.columnPo')}</th>
                    <th scope="col">{translate('dashboard.columnReceivedBy')}</th>
                    <th scope="col">{translate('dashboard.columnQuantity')}</th>
                    <th scope="col">{translate('dashboard.columnWhen')}</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((receipt) => (
                    <tr key={receipt.id}>
                      <td>{receipt.receipt_number}</td>
                      <td>{receipt.po_number}</td>
                      <td>{receipt.received_by}</td>
                      <td>{formatQuantity(receipt.total_quantity)}</td>
                      <td>{formatDateTime(receipt.received_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </DataTable>
            )
          }
        </CardBody>
      </section>
      <section className="section-block">
        <h2>{translate('dashboard.transactionsTitle')}</h2>
        <CardBody query={movementRows} loading={translate('dashboard.transactionsLoading')} hold={hold}>
          {(rows) =>
            rows.length === 0 ? (
              <EmptyState title={translate('dashboard.transactionsEmpty')} />
            ) : (
              <DataTable caption={translate('dashboard.transactionsCaption')}>
                <thead>
                  <tr>
                    <th scope="col">{translate('dashboard.columnTime')}</th>
                    <th scope="col">{translate('dashboard.columnSku')}</th>
                    <th scope="col">{translate('dashboard.columnWarehouse')}</th>
                    <th scope="col">{translate('dashboard.columnType')}</th>
                    <th scope="col">{translate('dashboard.columnQtyChange')}</th>
                    <th scope="col">{translate('dashboard.columnBalance')}</th>
                    <th scope="col">{translate('dashboard.columnReference')}</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((movement) => (
                    <tr key={movement.id}>
                      <td>{formatDateTime(movement.created_at)}</td>
                      <td><ProductLink productId={movement.product_id}>{movement.sku}</ProductLink></td>
                      <td>{movement.warehouse_code}</td>
                      <td>
                        <MovementBadge type={movement.movement_type} />
                      </td>
                      <td>{formatSignedQuantity(movement.quantity)}</td>
                      <td>{formatQuantity(movement.balance_after)}</td>
                      <td>{textOrDash(movement.receipt_number ?? movement.po_number ?? movement.note)}</td>
                    </tr>
                  ))}
                </tbody>
              </DataTable>
            )
          }
        </CardBody>
      </section>
    </div>
  )
}

function reorderLine(item: InventoryItem): string {
  return t('dashboard.reorderLine', {
    sku: item.sku,
    product: item.product_name,
    warehouse: item.warehouse_code,
    onHand: formatQuantity(item.quantity_on_hand),
    reorder: formatQuantity(item.reorder_point),
  })
}

function Metric({
  label,
  value,
  note,
  query,
  loading,
  hold,
}: {
  label: string
  value: string | null
  note: string
  query: ApiState<unknown>
  loading: string
  hold: boolean
}) {
  return (
    <section className="card" aria-label={label}>
      <h2>{label}</h2>
      <CardBody query={query} loading={loading} hold={hold}>
        {() => (
          <>
            <p className="metric">{value}</p>
            <p className="card-note">{note}</p>
          </>
        )}
      </CardBody>
    </section>
  )
}

function CardBody<T>({
  query,
  loading,
  hold,
  children,
}: {
  query: ApiState<T>
  loading: string
  hold: boolean
  children: (data: T) => ReactNode
}) {
  if (query.status === 'error') return <ErrorAlert error={query.error} />
  if (hold || query.status !== 'ready' || query.data === null) {
    return (
      <>
        <LoadingState label={loading} />
        <ThinkingPlaceholder />
      </>
    )
  }
  return <Reveal mode="block">{children(query.data)}</Reveal>
}
