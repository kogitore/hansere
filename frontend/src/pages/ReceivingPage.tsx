import { Button } from '@ui-sdk/react/button'
import { SegmentedControl, SegmentedControlIndicator, SegmentedControlItem } from '@ui-sdk/react/segmented-control'
import { Tabs, TabsList, TabsPanel, TabsTab } from '@ui-sdk/react/tabs'
import { Link, useSearchParams } from 'react-router'
import { client, type PurchaseOrderSummary, type ShipmentSummary } from '../api/client.ts'
import { useApi, type ApiState } from '../components/apiQuery.ts'
import { DataTable } from '../components/DataTable.tsx'
import { EmptyState } from '../components/EmptyState.tsx'
import { ErrorAlert } from '../components/ErrorAlert.tsx'
import { addCalendarDays, formatDate, formatEta, formatQuantity, taipeiToday } from '../components/format.ts'
import { PageHeader } from '../components/PageHeader.tsx'
import type { MessageKey } from '../i18n/catalog.ts'
import { useI18n } from '../i18n/I18nProvider.tsx'
import { Skeleton } from '../thinking/Skeleton.tsx'

type TabId = 'expected' | 'order'
type QueueView = 'table' | 'cards'
const viewKey = 'hansere.receiving.view'

function storedView(): QueueView {
  return localStorage.getItem(viewKey) === 'cards' ? 'cards' : 'table'
}
type GroupId = 'overdue' | 'today' | 'next' | 'later' | 'none'
type ShipmentPage = { items: ShipmentSummary[]; total: number }
type OrderPage = { items: PurchaseOrderSummary[]; total: number }

const groups: { id: GroupId; label: MessageKey }[] = [
  { id: 'overdue', label: 'receiving.group.overdue' },
  { id: 'today', label: 'receiving.group.today' },
  { id: 'next', label: 'receiving.group.next' },
  { id: 'later', label: 'receiving.group.later' },
  { id: 'none', label: 'receiving.group.none' },
]

export function ReceivingPage() {
  const { t } = useI18n()
  const [params, setParams] = useSearchParams()
  const tab: TabId = params.get('tab') === 'order' ? 'order' : 'expected'
  const requested = params.get('view')
  const view: QueueView = requested === 'cards' || requested === 'table' ? requested : storedView()
  const shipments = useApi(
    (signal) =>
      client.GET('/api/shipments', {
        params: { query: { status: ['in_transit'], limit: 100 } },
        signal,
      }),
    [],
  )
  const orders = useApi(
    (signal) =>
      client.GET('/api/purchase-orders', {
        params: { query: { status: ['partially_received', 'submitted'], limit: 100 } },
        signal,
      }),
    [],
  )

  function select(next: TabId) {
    const updated = new URLSearchParams(params)
    if (next === 'order') updated.set('tab', 'order')
    else updated.delete('tab')
    setParams(updated)
  }

  function selectView(next: QueueView | null) {
    if (next === null) return
    const updated = new URLSearchParams(params)
    if (next === 'cards') updated.set('view', 'cards')
    else updated.delete('view')
    localStorage.setItem(viewKey, next)
    setParams(updated)
  }

  return (
    <div className="page-stack">
      <PageHeader
        title={t('receiving.title')}
        actions={
          <SegmentedControl aria-label={t('receiving.view')} value={view} onValueChange={selectView}>
            <SegmentedControlIndicator />
            <SegmentedControlItem value="table">{t('receiving.view.table')}</SegmentedControlItem>
            <SegmentedControlItem value="cards">{t('receiving.view.cards')}</SegmentedControlItem>
          </SegmentedControl>
        }
      />
      <Tabs value={tab} onValueChange={(value) => { if (value === 'expected' || value === 'order') select(value) }}>
        <TabsList aria-label={t('receiving.views')}>
          <TabsTab value="expected">{t('receiving.tab.expected')}</TabsTab>
          <TabsTab value="order">{t('receiving.tab.order')}</TabsTab>
        </TabsList>
        <TabsPanel value="expected">
          {tab === 'expected' ? <ExpectedQueue query={shipments} view={view} onByOrder={() => select('order')} /> : null}
        </TabsPanel>
        <TabsPanel value="order">{tab === 'order' ? <OrderQueue query={orders} view={view} /> : null}</TabsPanel>
      </Tabs>
    </div>
  )
}

function ExpectedQueue({ query, view, onByOrder }: { query: ApiState<ShipmentPage>; view: QueueView; onByOrder: () => void }) {
  const { t } = useI18n()
  if (query.status === 'loading') return <QueueLoading label={t('receiving.loadingInbound')} columns={6} cards={view === 'cards'} />
  if (query.status === 'error') return <ErrorAlert error={query.error} />
  const rows = query.data?.items ?? []
  if (rows.length === 0) {
    return (
      <>
        <EmptyState title={t('receiving.expectedEmpty')} />
        <Button type="button" onClick={onByOrder}>
          {t('receiving.receiveByOrder')}
        </Button>
      </>
    )
  }
  const today = taipeiToday()
  const grouped = new Map<GroupId, ShipmentSummary[]>()
  for (const row of rows) {
    const id = bucket(row, today)
    const list = grouped.get(id) ?? []
    list.push(row)
    grouped.set(id, list)
  }
  return (
    <div className="page-stack">
      {groups.map((group) => {
        const members = grouped.get(group.id)
        if (members === undefined || members.length === 0) return null
        const sorted = [...members].sort(compareShipments)
        return (
          <section className="page-section receiving-group" key={group.id}>
            <header>
              <h2>
                {t(group.label)} {sorted.length}
              </h2>
            </header>
            {view === 'cards' ? (
              <div className="receiving-cards">
                {sorted.map((row) => (
                  <article className="card" key={row.id}>
                    <h3>{row.shipment_number}</h3>
                    <p><Link to={`/purchase-orders/${row.purchase_order_id}`}>{row.po_number}</Link></p>
                    <p>{row.supplier_name}</p>
                    <p>{row.shipping_method_name}</p>
                    <p>
                      {etaText(row.eta_earliest_date, row.eta_latest_date)}
                      {group.id === 'overdue' ? <span className="badge badge-overdue">{t('receiving.overdue')}</span> : null}
                    </p>
                    <Button className="receiving-card-action" type="button" aria-label={t('receiving.receive', { number: row.shipment_number })} render={<Link to={`/purchase-orders/${row.purchase_order_id}?receive=${row.id}`} />}>
                      {t('receiving.columnAction')}
                    </Button>
                  </article>
                ))}
              </div>
            ) : (
            <DataTable caption={t('receiving.caption.expected')}>
              <thead>
                <tr>
                  <th scope="col">{t('po.shipmentList.columnNumber')}</th>
                  <th scope="col">{t('po.shipmentList.columnPo')}</th>
                  <th scope="col">{t('po.shipmentList.columnSupplier')}</th>
                  <th scope="col">{t('po.shipmentList.columnShippingMethod')}</th>
                  <th scope="col">{t('po.shipmentList.columnExpectedArrival')}</th>
                  <th scope="col"><span className="sr-only">{t('common.actions')}</span></th>
                </tr>
              </thead>
              <tbody>
                {sorted.map((row) => (
                  <tr key={row.id}>
                    <td className="nowrap">{row.shipment_number}</td>
                    <td className="nowrap">
                      <Link to={`/purchase-orders/${row.purchase_order_id}`}>{row.po_number}</Link>
                    </td>
                    <td>{row.supplier_name}</td>
                    <td>{row.shipping_method_name}</td>
                    <td className="nowrap">
                      {etaText(row.eta_earliest_date, row.eta_latest_date)}
                      {group.id === 'overdue' ? <span className="badge badge-overdue">{t('receiving.overdue')}</span> : null}
                    </td>
                    <td className="row-actions">
                      <Button type="button" aria-label={t('receiving.receive', { number: row.shipment_number })} render={<Link to={`/purchase-orders/${row.purchase_order_id}?receive=${row.id}`} />}>
                        {t('receiving.columnAction')}
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </DataTable>
            )}
          </section>
        )
      })}
      <OmittedNote total={query.data?.total ?? rows.length} shown={rows.length} to="/shipments" label={t('nav.shipments')} />
    </div>
  )
}

function OrderQueue({ query, view }: { query: ApiState<OrderPage>; view: QueueView }) {
  const { t } = useI18n()
  if (query.status === 'loading') return <QueueLoading label={t('receiving.loadingOrders')} columns={6} cards={view === 'cards'} />
  if (query.status === 'error') return <ErrorAlert error={query.error} />
  const rows = [...(query.data?.items ?? [])].sort(compareOrders)
  if (rows.length === 0) return <EmptyState title={t('receiving.orderEmpty')} />
  return (
    <div className="page-stack">
      {view === 'cards' ? (
        <div className="receiving-cards">
          {rows.map((row) => (
            <article className="card" key={row.id}>
              <h3><Link to={`/purchase-orders/${row.id}`}>{row.po_number}</Link></h3>
              <p>{row.supplier_name}</p>
              <p>{row.warehouse_code}</p>
              <p>{formatDate(row.need_by_date)}</p>
              <p>
                {formatQuantity(row.total_quantity_received)} / {formatQuantity(row.total_quantity_ordered)}
                <progress max={Math.max(row.total_quantity_ordered, 1)} value={row.total_quantity_received} />
              </p>
              <Button className="receiving-card-action" type="button" aria-label={t('receiving.receive', { number: row.po_number })} render={<Link to={`/purchase-orders/${row.id}?receive=order`} />}>
                {t('receiving.columnAction')}
              </Button>
            </article>
          ))}
        </div>
      ) : (
      <DataTable caption={t('receiving.caption.orders')}>
        <thead>
          <tr>
            <th scope="col">{t('po.list.columnNumber')}</th>
            <th scope="col">{t('po.list.columnSupplier')}</th>
            <th scope="col">{t('po.list.columnWarehouse')}</th>
            <th scope="col">{t('po.list.columnNeedByDate')}</th>
            <th scope="col" className="cell-num">{t('receiving.columnReceived')}</th>
            <th scope="col"><span className="sr-only">{t('common.actions')}</span></th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.id}>
              <td className="nowrap">
                <Link to={`/purchase-orders/${row.id}`}>{row.po_number}</Link>
              </td>
              <td>{row.supplier_name}</td>
              <td>{row.warehouse_code}</td>
              <td className="nowrap">{formatDate(row.need_by_date)}</td>
              <td className="cell-num">
                {formatQuantity(row.total_quantity_received)} / {formatQuantity(row.total_quantity_ordered)}
              </td>
              <td className="row-actions">
                <Button type="button" aria-label={t('receiving.receive', { number: row.po_number })} render={<Link to={`/purchase-orders/${row.id}?receive=order`} />}>
                  {t('receiving.columnAction')}
                </Button>
              </td>
            </tr>
          ))}
        </tbody>
      </DataTable>
      )}
      <OmittedNote total={query.data?.total ?? rows.length} shown={rows.length} to="/purchase-orders" label={t('nav.purchaseOrders')} />
    </div>
  )
}

function QueueLoading({ label, columns, cards }: { label: string; columns: number; cards: boolean }) {
  if (cards) {
    return (
      <div>
        <p role="status">{label}</p>
        <div className="receiving-cards">
          {['a', 'b', 'c'].map((key) => (
            <div className="card" key={key}>
              <Skeleton />
            </div>
          ))}
        </div>
      </div>
    )
  }
  return (
    <div>
      <p role="status">{label}</p>
      <DataTable caption={label}>
        <tbody>
          {['a', 'b', 'c'].map((key) => (
            <tr key={key}>
              {Array.from({ length: columns }, (_, index) => (
                <td key={index}>
                  <Skeleton />
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </DataTable>
    </div>
  )
}

function OmittedNote({ total, shown, to, label }: { total: number; shown: number; to: string; label: string }) {
  const { t } = useI18n()
  const omitted = total - shown
  if (omitted <= 0) return null
  return (
    <p>
      {t('receiving.omitted', { count: omitted })} <Link to={to}>{label}</Link>
    </p>
  )
}

function etaText(earliest: string | null, latest: string | null): string {
  const first = dateOrNull(earliest)
  const last = dateOrNull(latest)
  if (first === null || last === null) return '\u2014'
  if (first === last) return formatDate(first)
  return formatEta(first, last)
}

function bucket(row: ShipmentSummary, today: string): GroupId {
  const earliest = dateOrNull(row.eta_earliest_date)
  const latest = dateOrNull(row.eta_latest_date)
  if (earliest === null || latest === null) return 'none'
  if (latest < today) return 'overdue'
  if (earliest <= today && latest >= today) return 'today'
  const limit = addCalendarDays(today, 7)
  if (limit !== null && earliest <= limit) return 'next'
  return 'later'
}

function dateOrNull(value: string | null): string | null {
  if (value === null || value.trim() === '') return null
  return value.slice(0, 10)
}

function compareShipments(left: ShipmentSummary, right: ShipmentSummary): number {
  const earliest = (dateOrNull(left.eta_earliest_date) ?? '').localeCompare(dateOrNull(right.eta_earliest_date) ?? '')
  if (earliest !== 0) return earliest
  const latest = (dateOrNull(left.eta_latest_date) ?? '').localeCompare(dateOrNull(right.eta_latest_date) ?? '')
  if (latest !== 0) return latest
  return left.shipment_number.localeCompare(right.shipment_number)
}

function compareOrders(left: PurchaseOrderSummary, right: PurchaseOrderSummary): number {
  const need = (left.need_by_date ?? '\uffff').localeCompare(right.need_by_date ?? '\uffff')
  if (need !== 0) return need
  return left.po_number.localeCompare(right.po_number)
}
