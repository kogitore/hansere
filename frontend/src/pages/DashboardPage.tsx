import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { client } from '../api/client.ts'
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
import type { PluralKey } from '../i18n/catalog.ts'
import { useI18n } from '../i18n/I18nProvider.tsx'
import {
  Reveal,
  Skeleton,
  ThinkingSteps,
  dashboardSteps,
  thinkingEnabled,
  useStagedContent,
} from '../thinking/index.ts'

const previewLimit = 5
const openOrdersPath = '/purchase-orders?status=submitted&status=partially_received'
const draftOrdersPath = '/purchase-orders?status=draft'
const belowReorderPath = '/inventory?stock_below_reorder=true'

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
  const draftRows = itemState(draftOrders)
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
        <section className="card" aria-label={translate('dashboard.purchaseOrders')}>
          <h2>{translate('dashboard.purchaseOrders')}</h2>
          <div className="count-pair">
            <div className="count-block">
              <h3>{translate('dashboard.openLabel')}</h3>
              <CardBody
                query={openRows}
                loading={translate('dashboard.openLoading')}
                hold={hold}
                reserve={<CountReserve note={translate('dashboard.openNote')} />}
              >
                {() => (
                  <>
                    <CountLink
                      to={openOrdersPath}
                      total={openOrders.data?.total ?? 0}
                      nameKey="dashboard.openLink"
                    />
                    <p className="card-note">{translate('dashboard.openNote')}</p>
                  </>
                )}
              </CardBody>
            </div>
            <div className="count-block">
              <h3>{translate('dashboard.draftLabel')}</h3>
              <CardBody
                query={draftRows}
                loading={translate('dashboard.draftLoading')}
                hold={hold}
                reserve={<CountReserve note={translate('dashboard.draftNote')} />}
              >
                {() => (
                  <>
                    <CountLink
                      to={draftOrdersPath}
                      total={draftOrders.data?.total ?? 0}
                      nameKey="dashboard.draftLink"
                    />
                    <p className="card-note">{translate('dashboard.draftNote')}</p>
                  </>
                )}
              </CardBody>
            </div>
          </div>
        </section>
        <section className="card card-wide" aria-label={translate('dashboard.belowReorder')}>
          <h2>{translate('dashboard.belowReorder')}</h2>
          <CardBody
            query={belowRows}
            loading={translate('dashboard.belowLoading')}
            hold={hold}
            reserve={<BelowReserve />}
          >
            {(rows) => {
              const total = below.data?.total ?? 0
              return (
                <>
                  <CountLink
                    to={belowReorderPath}
                    total={total}
                    nameKey="dashboard.belowLink"
                  />
                  <p className="card-note">{translate('dashboard.belowNote')}</p>
                  {rows.length === 0 ? <p className="muted">{translate('dashboard.belowEmpty')}</p> : null}
                  {rows.length > 0 ? (
                    <>
                      <DataTable dense caption={translate('dashboard.belowCaption')}>
                        <thead>
                          <tr>
                            <th scope="col">{translate('dashboard.columnSku')}</th>
                            <th scope="col">{translate('dashboard.columnProduct')}</th>
                            <th scope="col">{translate('dashboard.columnWarehouse')}</th>
                            <th scope="col" className="cell-num">{translate('dashboard.columnOnHand')}</th>
                            <th scope="col" className="cell-num">{translate('dashboard.columnReorderPoint')}</th>
                          </tr>
                        </thead>
                        <tbody>
                          {rows.map((item) => (
                            <tr key={`${item.product_id}-${item.warehouse_id}`}>
                              <td className="nowrap"><ProductLink productId={item.product_id}>{item.sku}</ProductLink></td>
                              <td className="cell-truncate" title={item.product_name}>{item.product_name}</td>
                              <td className="nowrap">{item.warehouse_code}</td>
                              <td className="cell-num">{formatQuantity(item.quantity_on_hand)}</td>
                              <td className="cell-num">{formatQuantity(item.reorder_point)}</td>
                            </tr>
                          ))}
                        </tbody>
                      </DataTable>
                      <p className="card-more">
                        <Link to={belowReorderPath}>{translate('dashboard.viewAll', { total: fmt.quantity(total) })}</Link>
                      </p>
                    </>
                  ) : null}
                </>
              )
            }}
          </CardBody>
        </section>
      </div>
      <section className="section-block">
        <h2>{translate('dashboard.receiptsTitle')}</h2>
        <CardBody
          query={receiptRows}
          loading={translate('dashboard.receiptsLoading')}
          hold={hold}
          reserve={<ReceiptsReserve />}
        >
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
                      <td className="nowrap">{receipt.receipt_number}</td>
                      <td className="nowrap"><Link to={`/purchase-orders/${receipt.purchase_order_id}`}>{receipt.po_number}</Link></td>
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
        <CardBody
          query={movementRows}
          loading={translate('dashboard.transactionsLoading')}
          hold={hold}
          reserve={<TransactionsReserve />}
        >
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

function CountLink({ to, total, nameKey }: { to: string; total: number; nameKey: PluralKey }) {
  const { tn, fmt } = useI18n()
  const formatted = fmt.quantity(total)
  return (
    <p className="metric">
      <Link to={to} aria-label={tn(nameKey, total, { total: formatted })}>
        {formatted}
      </Link>
    </p>
  )
}

function CardBody<T>({
  query,
  loading,
  hold,
  reserve,
  children,
}: {
  query: ApiState<T>
  loading: string
  hold: boolean
  reserve: ReactNode
  children: (data: T) => ReactNode
}) {
  const showError = query.status === 'error'
  const showPending = !showError && (hold || query.status !== 'ready' || query.data === null)
  const readyData = !showError && !showPending ? query.data : null
  return (
    <div className="reserve" data-reserve="">
      {showPending ? (
        <div className="sr-only">
          <LoadingState label={loading} />
        </div>
      ) : null}
      <div className={showPending ? 'reserve-mirror' : 'reserve-mirror is-quiet'} aria-hidden="true">
        <div className="thinking-reveal">{reserve}</div>
      </div>
      {showError ? (
        <div className="reserve-live">
          <div className="thinking-reveal">
            <ErrorAlert error={query.error} />
          </div>
        </div>
      ) : null}
      {readyData !== null ? (
        <div className="reserve-live">
          <Reveal mode="block">{children(readyData)}</Reveal>
        </div>
      ) : null}
    </div>
  )
}

function CountReserve({ note }: { note: string }) {
  return (
    <>
      <p className="metric">
        <span className="reserve-cell reserve-metric">
          <span className="reserve-strut">0</span>
          <Skeleton />
        </span>
      </p>
      <p className="card-note">{note}</p>
    </>
  )
}

function MetricReserve() {
  return (
    <p className="metric">
      <span className="reserve-cell reserve-metric">
        <span className="reserve-strut">0</span>
        <Skeleton />
      </span>
    </p>
  )
}

function ActionReserve({ label }: { label: string }) {
  return (
    <p className="card-more">
      <span className="reserve-cell reserve-action">
        <span className="reserve-strut">{label}</span>
        <Skeleton />
      </span>
    </p>
  )
}

function ReserveTable({
  dense = false,
  caption,
  headers,
  linkColumn,
  badgeColumn,
}: {
  dense?: boolean
  caption: string
  headers: readonly { label: string; className?: string }[]
  linkColumn?: number
  badgeColumn?: number
}) {
  return (
    <div className="reserve-table">
      <DataTable dense={dense} caption={caption}>
        <thead>
          <tr>
            {headers.map((header) => (
              <th key={header.label} scope="col" className={header.className}>
                {header.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {Array.from({ length: previewLimit }, (_, row) => (
            <tr key={row} data-reserve-row="">
              {headers.map((header, column) => (
                <td key={header.label} className={header.className}>
                  <span className="reserve-cell">
                    {column === badgeColumn ? (
                      <span className="badge reserve-strut" />
                    ) : (
                      <span className={column === linkColumn ? 'reserve-link' : 'reserve-strut'} />
                    )}
                    <Skeleton />
                  </span>
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </DataTable>
    </div>
  )
}

function BelowReserve() {
  const { t } = useI18n()
  return (
    <>
      <MetricReserve />
      <p className="card-note">{t('dashboard.belowNote')}</p>
      <ReserveTable
        dense
        caption={t('dashboard.belowCaption')}
        linkColumn={0}
        headers={[
          { label: t('dashboard.columnSku') },
          { label: t('dashboard.columnProduct') },
          { label: t('dashboard.columnWarehouse') },
          { label: t('dashboard.columnOnHand'), className: 'cell-num' },
          { label: t('dashboard.columnReorderPoint'), className: 'cell-num' },
        ]}
      />
      <ActionReserve label={t('dashboard.viewAll', { total: '00' })} />
    </>
  )
}

function ReceiptsReserve() {
  const { t } = useI18n()
  return (
    <ReserveTable
      caption={t('dashboard.receiptsCaption')}
      linkColumn={1}
      headers={[
        { label: t('dashboard.columnReceipt') },
        { label: t('dashboard.columnPo') },
        { label: t('dashboard.columnReceivedBy') },
        { label: t('dashboard.columnQuantity') },
        { label: t('dashboard.columnWhen') },
      ]}
    />
  )
}

function TransactionsReserve() {
  const { t } = useI18n()
  return (
    <ReserveTable
      caption={t('dashboard.transactionsCaption')}
      linkColumn={1}
      badgeColumn={3}
      headers={[
        { label: t('dashboard.columnTime') },
        { label: t('dashboard.columnSku') },
        { label: t('dashboard.columnWarehouse') },
        { label: t('dashboard.columnType') },
        { label: t('dashboard.columnQtyChange') },
        { label: t('dashboard.columnBalance') },
        { label: t('dashboard.columnReference') },
      ]}
    />
  )
}
