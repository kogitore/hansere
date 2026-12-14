import { client, type ShipmentStatus } from '../api/client.ts'
import { fetchAllPages } from '../api/pages.ts'
import { useCurrentUser } from '../app/AuthProvider.tsx'
import { useApi } from '../components/apiQuery.ts'
import { ShipmentStatusBadge } from '../components/badges.tsx'
import { DataTable } from '../components/DataTable.tsx'
import { EmptyState } from '../components/EmptyState.tsx'
import { FilterBar, type FilterColumn } from '../components/FilterBar.tsx'
import { formatDate, formatEta } from '../components/format.ts'
import { bindFilters, idOptions, itemState, labelledOptions, numberParams, picked, useListQuery } from '../components/listQuery.ts'
import { ListPager } from '../components/Pagination.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import type { MessageKey } from '../i18n/catalog.ts'
import { useI18n } from '../i18n/I18nProvider.tsx'
import { ThinkingGate, shipmentListSteps } from '../thinking/index.ts'

const shipmentStatuses = ['in_transit', 'received', 'cancelled'] as const satisfies readonly ShipmentStatus[]

const shipmentStatusKey: Record<ShipmentStatus, MessageKey> = {
  in_transit: 'enums.shipmentStatus.in_transit',
  received: 'enums.shipmentStatus.received',
  cancelled: 'enums.shipmentStatus.cancelled',
}

export function ShipmentsPage() {
  const { t } = useI18n()
  const core = useCurrentUser().role === 'core'
  const list = useListQuery()
  const statuses = list.many('status')
  const orderIds = list.many('purchase_order_id')
  const supplierIds = list.many('supplier_id')
  const methodIds = list.many('shipping_method_id')
  const shipments = useApi(
    (signal) =>
      client.GET('/api/shipments', {
        params: {
          query: {
            status: picked(statuses, shipmentStatuses),
            purchase_order_id: numberParams(orderIds),
            supplier_id: numberParams(supplierIds),
            shipping_method_id: numberParams(methodIds),
            limit: list.limit,
            offset: list.offset,
          },
        },
        signal,
      }),
    [statuses.join(','), orderIds.join(','), supplierIds.join(','), methodIds.join(','), list.limit, list.offset],
  )
  const orders = useApi(
    (signal) => fetchAllPages((window, next) => client.GET('/api/purchase-orders', { params: { query: window }, signal: next }), signal),
    [],
  )
  const suppliers = useApi(
    (signal) => fetchAllPages((window, next) => client.GET('/api/suppliers', { params: { query: window }, signal: next }), signal),
    [],
  )
  const methods = useApi(
    (signal) => fetchAllPages((window, next) => client.GET('/api/shipping-methods', { params: { query: window }, signal: next }), signal),
    [],
  )
  const rows = itemState(shipments)
  const filters = bindFilters(list, [])
  const columns: FilterColumn[] = [
    { id: 'status', label: t('po.shipmentList.columnStatus'), multiple: true, options: labelledOptions(shipmentStatuses, (value) => t(shipmentStatusKey[value])), selected: statuses },
    {
      id: 'purchase_order_id',
      label: t('po.shipmentList.columnPo'),
      multiple: true,
      options: idOptions(orders.data ?? [], (order) => order.po_number),
      selected: orderIds,
    },
    ...(core
      ? [
          {
            id: 'supplier_id',
            label: t('po.shipmentList.columnSupplier'),
            multiple: true,
            options: idOptions(suppliers.data ?? [], (supplier) => t('common.codeName', { code: supplier.code, name: supplier.name })),
            selected: supplierIds,
          },
        ]
      : []),
    {
      id: 'shipping_method_id',
      label: t('po.shipmentList.columnShippingMethod'),
      multiple: true,
      options: idOptions(methods.data ?? [], (method) => method.name),
      selected: methodIds,
    },
  ]

  return (
    <div className="page-stack">
      <PageHeader title={t('po.shipmentList.title')} />
      <FilterBar
        columns={columns}
        onChange={filters.onChange}
        onClear={filters.onClear}
        onClearAll={() => list.clearFilters(['status', 'purchase_order_id', 'supplier_id', 'shipping_method_id'])}
      />
      <ThinkingGate
        query={rows}
        loading={t('po.shipmentList.loading')}
        plan={rows.status === 'ready' && rows.data !== null ? shipmentListSteps(rows.data) : null}
      >
        {(listRows) =>
          listRows.length === 0 ? (
            <EmptyState title={t('po.shipmentList.empty')} />
          ) : (
            <DataTable caption={t('po.shipmentList.caption')}>
              <thead>
                <tr>
                  <th scope="col">{t('po.shipmentList.columnNumber')}</th>
                  <th scope="col">{t('po.shipmentList.columnPo')}</th>
                  <th scope="col">{t('po.shipmentList.columnSupplier')}</th>
                  <th scope="col">{t('po.shipmentList.columnShippingMethod')}</th>
                  <th scope="col">{t('po.shipmentList.columnStatus')}</th>
                  <th scope="col">{t('po.shipmentList.columnShippedDate')}</th>
                  <th scope="col">{t('po.shipmentList.columnExpectedArrival')}</th>
                </tr>
              </thead>
              <tbody>
                {listRows.map((shipment) => (
                  <tr key={shipment.id}>
                    <td>{shipment.shipment_number}</td>
                    <td>{shipment.po_number}</td>
                    <td>{shipment.supplier_name}</td>
                    <td>{shipment.shipping_method_name}</td>
                    <td>
                      <ShipmentStatusBadge status={shipment.status} />
                    </td>
                    <td>{formatDate(shipment.shipped_date)}</td>
                    <td>{formatEta(shipment.eta_earliest_date, shipment.eta_latest_date)}</td>
                  </tr>
                ))}
              </tbody>
            </DataTable>
          )
        }
      </ThinkingGate>
      <ListPager
        ready={shipments.status === 'ready' && shipments.data !== null}
        page={list.page}
        size={list.size}
        total={shipments.data?.total ?? 0}
        onPage={list.setPage}
        onSize={list.setSize}
      />
    </div>
  )
}
