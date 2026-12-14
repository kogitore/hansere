import { Link } from 'react-router'
import { client, type PromiseStatus, type PurchaseOrderStatus } from '../api/client.ts'
import { fetchAllPages } from '../api/pages.ts'
import { useCurrentUser } from '../app/AuthProvider.tsx'
import { useApi } from '../components/apiQuery.ts'
import { StatusBadge } from '../components/badges.tsx'
import { DataTable } from '../components/DataTable.tsx'
import { EmptyState } from '../components/EmptyState.tsx'
import { FilterBar, type FilterColumn } from '../components/FilterBar.tsx'
import { formatDate, formatEta, textOrDash } from '../components/format.ts'
import { bindFilters, idOptions, itemState, labelledOptions, numberParams, picked, useListQuery } from '../components/listQuery.ts'
import { Money } from '../components/Money.tsx'
import { ListPager } from '../components/Pagination.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import type { MessageKey } from '../i18n/catalog.ts'
import { useI18n } from '../i18n/I18nProvider.tsx'
import { ThinkingGate, purchaseOrderListSteps } from '../thinking/index.ts'

const statusValues = ['draft', 'submitted', 'partially_received', 'received', 'cancelled'] as const satisfies readonly PurchaseOrderStatus[]
const promiseValues = ['unconfirmed', 'partial', 'confirmed'] as const satisfies readonly PromiseStatus[]

const statusKey: Record<PurchaseOrderStatus, MessageKey> = {
  draft: 'enums.purchaseOrderStatus.draft',
  submitted: 'enums.purchaseOrderStatus.submitted',
  partially_received: 'enums.purchaseOrderStatus.partially_received',
  received: 'enums.purchaseOrderStatus.received',
  cancelled: 'enums.purchaseOrderStatus.cancelled',
}

const promiseKey: Record<PromiseStatus, MessageKey> = {
  unconfirmed: 'enums.promiseStatus.unconfirmed',
  partial: 'enums.promiseStatus.partial',
  confirmed: 'enums.promiseStatus.confirmed',
}

function EtaRange({ earliest, latest }: { earliest: string | null; latest: string | null }) {
  const { t } = useI18n()
  if (!earliest || !latest) return <span className="nowrap">{formatEta(earliest, latest)}</span>
  return (
    <>
      <span className="nowrap">{t('po.list.etaFrom', { date: formatDate(earliest) })}</span>{' '}
      <span className="nowrap">{formatDate(latest)}</span>
    </>
  )
}

export function PurchaseOrdersPage() {
  const user = useCurrentUser()
  const { t } = useI18n()
  const satellite = user.role === 'satellite'
  const list = useListQuery()
  const statuses = list.many('status')
  const promises = list.many('promise_status')
  const supplierIds = list.many('supplier_id')
  const warehouseIds = list.many('warehouse_id')
  const methodIds = list.many('shipping_method_id')
  const orders = useApi(
    (signal) =>
      client.GET('/api/purchase-orders', {
        params: {
          query: {
            status: picked(statuses, statusValues),
            promise_status: picked(promises, promiseValues),
            supplier_id: numberParams(supplierIds),
            warehouse_id: numberParams(warehouseIds),
            shipping_method_id: numberParams(methodIds),
            limit: list.limit,
            offset: list.offset,
          },
        },
        signal,
      }),
    [statuses.join(','), promises.join(','), supplierIds.join(','), warehouseIds.join(','), methodIds.join(','), list.limit, list.offset],
  )
  const suppliers = useApi(
    (signal) => fetchAllPages((window, next) => client.GET('/api/suppliers', { params: { query: window }, signal: next }), signal),
    [],
  )
  const warehouses = useApi(
    (signal) => fetchAllPages((window, next) => client.GET('/api/warehouses', { params: { query: window }, signal: next }), signal),
    [],
  )
  const methods = useApi(
    (signal) =>
      fetchAllPages((window, next) => client.GET('/api/shipping-methods', { params: { query: window }, signal: next }), signal),
    [],
  )
  const rows = itemState(orders)
  const filters = bindFilters(list, [])
  const columns: FilterColumn[] = [
    { id: 'status', label: t('po.list.columnStatus'), multiple: true, options: labelledOptions(statusValues, (value) => t(statusKey[value])), selected: statuses },
    { id: 'promise_status', label: t('po.promise.statusLabel'), multiple: true, options: labelledOptions(promiseValues, (value) => t(promiseKey[value])), selected: promises },
    ...(satellite
      ? []
      : [
          {
            id: 'supplier_id',
            label: t('po.list.columnSupplier'),
            multiple: true,
            options: idOptions(suppliers.data ?? [], (supplier) => t('common.codeName', { code: supplier.code, name: supplier.name })),
            selected: supplierIds,
          },
        ]),
    {
      id: 'warehouse_id',
      label: t('po.list.columnWarehouse'),
      multiple: true,
      options: idOptions(warehouses.data ?? [], (warehouse) => t('common.codeName', { code: warehouse.code, name: warehouse.name })),
      selected: warehouseIds,
    },
    {
      id: 'shipping_method_id',
      label: t('po.list.columnShippingMethod'),
      multiple: true,
      options: idOptions(methods.data ?? [], (method) => method.name),
      selected: methodIds,
    },
  ]

  return (
    <div className="page-stack">
      <PageHeader
        title={satellite ? t('po.list.myTitle') : t('po.list.title')}
        actions={
          satellite ? undefined : (
            <Link className="solid-button" to="/purchase-orders/new">
              {t('po.list.newButton')}
            </Link>
          )
        }
      />
      <FilterBar
        columns={columns}
        onChange={filters.onChange}
        onClear={filters.onClear}
        onClearAll={() => list.clearFilters(['status', 'promise_status', 'supplier_id', 'warehouse_id', 'shipping_method_id'])}
      />
      <ThinkingGate
        query={rows}
        loading={t('po.list.loading')}
        plan={rows.status === 'ready' && rows.data !== null ? purchaseOrderListSteps(rows.data) : null}
      >
        {(rows) =>
          rows.length === 0 ? (
            <EmptyState title={t('po.list.emptyTitle')} detail={t('po.list.emptyDetail')} />
          ) : (
            <DataTable caption={t('po.list.caption')} dense>
              <thead>
                <tr>
                  <th scope="col">{t('po.list.columnNumber')}</th>
                  <th scope="col">{t('po.list.columnSupplier')}</th>
                  <th scope="col">{t('po.list.columnWarehouse')}</th>
                  <th scope="col">{t('po.list.columnStatus')}</th>
                  <th scope="col">{t('po.list.columnOrderDate')}</th>
                  <th scope="col">{t('po.list.columnNeedByDate')}</th>
                  <th scope="col">{t('po.list.columnShippingMethod')}</th>
                  <th scope="col">{t('po.list.columnExpectedArrival')}</th>
                  <th scope="col">{t('po.list.columnSuggestedShip')}</th>
                  <th scope="col">{t('po.list.columnSuggestedDelivery')}</th>
                  <th scope="col">{t('po.list.columnTotal')}</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((order) => (
                  <tr key={order.id}>
                    <td className="nowrap">
                      <Link to={`/purchase-orders/${order.id}`}>{order.po_number}</Link>
                    </td>
                    <td>{order.supplier_name}</td>
                    <td className="nowrap">{order.warehouse_code}</td>
                    <td className="nowrap">
                      <StatusBadge status={order.status} />
                    </td>
                    <td className="nowrap">{formatDate(order.order_date)}</td>
                    <td className="nowrap">{formatDate(order.need_by_date)}</td>
                    <td>{textOrDash(order.shipping_method_name)}</td>
                    <td>
                      <EtaRange earliest={order.eta_earliest_date} latest={order.eta_latest_date} />
                    </td>
                    <td className="nowrap">{formatDate(order.suggested_ship_date)}</td>
                    <td className="nowrap">{formatDate(order.suggested_delivery_date)}</td>
                    <td className="nowrap">
                      <Money value={order.total_amount} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </DataTable>
          )
        }
      </ThinkingGate>
      <ListPager
        ready={orders.status === 'ready' && orders.data !== null}
        page={list.page}
        size={list.size}
        total={orders.data?.total ?? 0}
        onPage={list.setPage}
        onSize={list.setSize}
      />
    </div>
  )
}
