import { Button } from '@ui-sdk/react/button'
import { Dialog, DialogBackdrop, DialogClose, DialogContent, DialogDescription, DialogTitle } from '@ui-sdk/react/dialog'
import { Field, FieldLabel } from '@ui-sdk/react/field'
import { Textarea } from '@ui-sdk/react/textarea'
import { useEffect, useRef, useState } from 'react'
import { useParams, useSearchParams } from 'react-router'
import { ProductLink } from '../components/ProductLink.tsx'
import {
  client,
  type ChangeDecision,
  type ChangeField,
  type ChangeRequest,
  type ChangeRequestCreate,
  type ChangeRequestStatus,
  type ErrorResponse,
  type EtaSource,
  type GoodsReceipt,
  type GoodsReceiptCreate,
  type GoodsReceiptSummary,
  type InspectionMode,
  type LeadTimeSource,
  type PromiseConfirmation,
  type PromiseStatus,
  type PurchaseOrder,
  type ResolvedReceivingMode,
  type Shipment,
  type ShipmentCreate,
  type ShipmentSummary,
  type UserRole,
  type Warehouse,
} from '../api/client.ts'
import { fetchAllPages } from '../api/pages.ts'
import { useApi } from '../components/apiQuery.ts'
import { ChangeRequestStatusBadge, ShipmentStatusBadge, StatusBadge } from '../components/badges.tsx'
import { DataTable } from '../components/DataTable.tsx'
import { EmptyState } from '../components/EmptyState.tsx'
import { PrivateNotesPanel } from '../components/PrivateNotesPanel.tsx'
import { ErrorAlert } from '../components/ErrorAlert.tsx'
import { settle } from '../components/errors.ts'
import { FilterBar, type FilterColumn } from '../components/FilterBar.tsx'
import { FormDialog } from '../components/FormDialog.tsx'
import { ChoiceField, IntegerField, TextField } from '../components/fields.tsx'
import { addCalendarDays, blankToNull, etaPreview, formatDate, formatDateTime, formatEta, formatQuantity, taipeiToday, textOrDash } from '../components/format.ts'
import { bindFilters, idOptions, itemState, labelledOptions, numberParams, picked, useListQuery } from '../components/listQuery.ts'
import { LoadingState } from '../components/LoadingState.tsx'
import { ListPager } from '../components/Pagination.tsx'
import { Money } from '../components/Money.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import { ReceiptCorrectionDialog } from '../components/ReceiptCorrectionDialog.tsx'
import { RejectionCodeFields, focusRejectionField, useRejectionReasons } from '../components/rejectionCodes.tsx'
import { inspectionModeKey, inspectionModesAtLeast, receivingStatus, suggestedSampleSize } from '../components/receivingCopy.ts'
import { QueryGate } from '../components/QueryGate.tsx'
import { useToaster } from '../components/ToastProvider.tsx'
import { useCurrentUser } from '../app/AuthProvider.tsx'
import type { MessageKey } from '../i18n/catalog.ts'
import { useI18n } from '../i18n/I18nProvider.tsx'
import {
  ThinkingSteps,
  acceptChangeRequestSteps,
  createShipmentSteps,
  promiseConfirmationSteps,
  receiveGoodsSteps,
  submitPurchaseOrderSteps,
  useThinking,
} from '../thinking/index.ts'

type ThinkRun = ReturnType<typeof useThinking>['run']

const promiseStatusKey: Record<PromiseStatus, MessageKey> = {
  unconfirmed: 'enums.promiseStatus.unconfirmed',
  partial: 'enums.promiseStatus.partial',
  confirmed: 'enums.promiseStatus.confirmed',
}

const scheduleStatusKey: Record<PurchaseOrder['schedule_status'], MessageKey> = {
  on_time: 'enums.scheduleStatus.on_time',
  late: 'enums.scheduleStatus.late',
  need_date_passed: 'enums.scheduleStatus.need_date_passed',
  no_need_date: 'enums.scheduleStatus.no_need_date',
  no_shipping_method: 'enums.scheduleStatus.no_shipping_method',
  closed: 'enums.scheduleStatus.closed',
}

const scheduleBadgeClass: Record<PurchaseOrder['schedule_status'], string> = {
  on_time: 'badge badge-ok',
  late: 'badge badge-adjustment',
  need_date_passed: 'badge badge-below',
  no_need_date: 'badge badge-draft',
  no_shipping_method: 'badge badge-adjustment',
  closed: 'badge badge-inactive',
}

const changeFieldKey: Record<ChangeField, MessageKey> = {
  promised_date: 'enums.changeField.promised_date',
  quantity_ordered: 'enums.changeField.quantity_ordered',
  unit_cost: 'enums.changeField.unit_cost',
}

const changeRequestStatusKey: Record<ChangeRequestStatus, MessageKey> = {
  pending: 'enums.changeRequestStatus.pending',
  accepted: 'enums.changeRequestStatus.accepted',
  rejected: 'enums.changeRequestStatus.rejected',
  withdrawn: 'enums.changeRequestStatus.withdrawn',
}

const userRoleKey: Record<UserRole, MessageKey> = {
  core: 'enums.userRole.core',
  satellite: 'enums.userRole.satellite',
}

const etaSourceKey: Record<EtaSource, MessageKey> = {
  shipment: 'enums.etaSource.shipment',
  promised: 'enums.etaSource.promised',
  order: 'enums.etaSource.order',
  computed: 'enums.etaSource.computed',
  none: 'enums.etaSource.none',
  received: 'enums.etaSource.received',
}

const leadTimeSourceKey: Record<LeadTimeSource, MessageKey> = {
  item_method: 'enums.leadTimeSource.item_method',
  item: 'enums.leadTimeSource.item',
  supplier_default: 'enums.leadTimeSource.supplier_default',
}

function marked(value: string, source: string): string {
  return `${value} \u00b7 ${source}`
}

const changeFieldValues: ChangeField[] = ['promised_date', 'quantity_ordered', 'unit_cost']
const changeStatusValues: ChangeRequestStatus[] = ['pending', 'accepted', 'rejected', 'withdrawn']
const roleValues: UserRole[] = ['core', 'satellite']

function isChangeField(value: string | null): value is ChangeField {
  return changeFieldValues.some((option) => option === value)
}

export function PurchaseOrderDetailPage() {
  const { t, tn } = useI18n()
  const params = useParams()
  const idText = params.id ?? ''
  const id = Number(idText)
  const valid = Number.isInteger(id) && id > 0
  const orderQuery = useApi((signal) => {
    if (!valid) {
      return Promise.resolve({
        error: { code: 'not_found', message: t('po.detail.notFound') },
        response: new Response(null, { status: 404 }),
      })
    }
    return client.GET('/api/purchase-orders/{purchase_order_id}', {
      params: { path: { purchase_order_id: id } },
      signal,
    })
  }, [id, valid])
  const receipts = useListQuery('gr')
  const receiptWarehouses = receipts.many('warehouse_id')
  const receiptsQuery = useApi((signal) => {
    if (!valid) {
      return Promise.resolve({
        data: { items: [], total: 0, limit: receipts.limit, offset: receipts.offset },
        response: new Response(null, { status: 200 }),
      })
    }
    return client.GET('/api/goods-receipts', {
      params: {
        query: {
          purchase_order_id: [id],
          warehouse_id: numberParams(receiptWarehouses),
          limit: receipts.limit,
          offset: receipts.offset,
        },
      },
      signal,
    })
  }, [id, valid, receiptWarehouses.join(','), receipts.limit, receipts.offset])
  const warehouses = useApi(
    (signal) => fetchAllPages((window, next) => client.GET('/api/warehouses', { params: { query: window }, signal: next }), signal),
    [],
  )
  const receiptRows = itemState(receiptsQuery)
  const receiptFilters = bindFilters(receipts, [])
  const receiptColumns: FilterColumn[] = [
    {
      id: 'warehouse_id',
      label: t('po.detail.warehouse'),
      multiple: true,
      options: idOptions(warehouses.data ?? [], (warehouse) => t('common.codeName', { code: warehouse.code, name: warehouse.name })),
      selected: receiptWarehouses,
    },
  ]
  const user = useCurrentUser()
  const canManage = user.role === 'core'
  const thinking = useThinking()
  const [actionError, setActionError] = useState<ErrorResponse | null>(null)
  const [receiveOpen, setReceiveOpen] = useState(false)
  const [linkedShipment, setLinkedShipment] = useState<Shipment | null>(null)
  const [searchParams, setSearchParams] = useSearchParams()
  const receiveParam = searchParams.get('receive')
  const consumedReceive = useRef<string | null>(null)
  const order = orderQuery.data
  const missing = !valid || (orderQuery.status === 'error' && orderQuery.error?.code === 'not_found')

  function dismissReceive() {
    setLinkedShipment(null)
    setReceiveOpen(false)
    if (receiveParam === null) return
    const next = new URLSearchParams(searchParams)
    next.delete('receive')
    setSearchParams(next, { replace: true })
  }

  useEffect(() => {
    if (receiveParam === null) {
      consumedReceive.current = null
      return
    }
    if (consumedReceive.current === receiveParam || order === null || !canManage) return
    if (order.status !== 'submitted' && order.status !== 'partially_received') return
    consumedReceive.current = receiveParam
    const shipmentId = linkedShipmentId(order, receiveParam)
    if (shipmentId === null) {
      setLinkedShipment(null)
      setReceiveOpen(true)
      return
    }
    const controller = new AbortController()
    let active = true
    void client
      .GET('/api/shipments/{shipment_id}', {
        params: { path: { shipment_id: shipmentId } },
        signal: controller.signal,
      })
      .then((result) => {
        if (!active) return
        const data = result.response.ok && result.data !== undefined && result.data.purchase_order_id === order.id ? result.data : null
        setLinkedShipment(data)
        setReceiveOpen(true)
      })
      .catch(() => {
        if (!active) return
        setLinkedShipment(null)
        setReceiveOpen(true)
      })
    return () => {
      active = false
      controller.abort()
    }
  }, [canManage, order, receiveParam])

  async function runAction(path: 'submit' | 'cancel') {
    if (!valid || order === null) return
    setActionError(null)
    const result =
      path === 'submit'
        ? await thinking.run(submitPurchaseOrderSteps({ poNumber: order.po_number }), () =>
            settle<PurchaseOrder>(
              client.POST('/api/purchase-orders/{purchase_order_id}/submit', {
                params: { path: { purchase_order_id: id } },
              }),
            ),
          )
        : await settle<PurchaseOrder>(
            client.POST('/api/purchase-orders/{purchase_order_id}/cancel', {
              params: { path: { purchase_order_id: id } },
            }),
          )
    if ('error' in result) {
      setActionError(result.error)
      return
    }
    orderQuery.reload()
  }

  return (
    <div className="page-stack">
      <PageHeader
        title={order?.po_number ?? t('po.detail.fallbackTitle')}
        back={{ label: canManage ? t('po.list.title') : t('po.list.myTitle'), to: '/purchase-orders' }}
        actions={
          order && canManage ? (
            <>
              {order.status === 'draft' || (order.status === 'submitted' && order.total_quantity_received === 0) ? (
                <Button onClick={() => void runAction('cancel')}>{t('po.detail.cancel')}</Button>
              ) : null}
              {order.status === 'draft' ? (
                <Button data-variant="solid" onClick={() => void runAction('submit')}>
                  {t('po.detail.submit')}
                </Button>
              ) : null}
              {order.status === 'submitted' || order.status === 'partially_received' ? (
                <Button data-variant="solid" onClick={() => {
                  setLinkedShipment(null)
                  setReceiveOpen(true)
                }}>
                  {t('po.detail.receiveButton')}
                </Button>
              ) : null}
            </>
          ) : undefined
        }
      />
      <p className="record-id">{idText}</p>
      {orderQuery.status === 'loading' ? <LoadingState label={t('po.detail.loading')} /> : null}
      {missing ? <ErrorAlert error={{ code: 'not_found', message: t('po.detail.notFound') }} /> : null}
      {!missing && orderQuery.status === 'error' ? <ErrorAlert error={orderQuery.error} /> : null}
      {order ? (
        <>
          <dl className="meta-grid">
            <div>
              <dt>{t('po.detail.status')}</dt>
              <dd>
                <StatusBadge status={order.status} />
              </dd>
            </div>
            <div>
              <dt>{t('po.detail.supplier')}</dt>
              <dd>{order.supplier_name}</dd>
            </div>
            <div>
              <dt>{t('po.detail.warehouse')}</dt>
              <dd>{order.warehouse_code}</dd>
            </div>
            <div>
              <dt>{t('po.detail.orderDate')}</dt>
              <dd>{formatDate(order.order_date)}</dd>
            </div>
            {user.role === 'core' ? (
              <div>
                <dt>{t('po.detail.orderedBy')}</dt>
                <dd>{textOrDash(order.submitted_by)}</dd>
              </div>
            ) : null}
            <div>
              <dt>{t('po.detail.needByDate')}</dt>
              <dd>{formatDate(order.need_by_date)}</dd>
            </div>
            <div>
              <dt>{t('po.detail.shippingMethod')}</dt>
              <dd>{textOrDash(order.shipping_method_name)}</dd>
            </div>
            <div>
              <dt>{t('po.detail.leadTime')}</dt>
              <dd>{marked(tn('po.detail.leadTimeDays', order.lead_time_days), t(leadTimeSourceKey[order.lead_time_source]))}</dd>
            </div>
            <div>
              <dt>{t('po.detail.currentEta')}</dt>
              <dd>{marked(formatEta(order.current_eta_earliest_date, order.current_eta_latest_date), t(etaSourceKey[order.current_eta_source]))}</dd>
            </div>
            <div>
              <dt>{t('po.detail.plannedEta')}</dt>
              <dd>{formatEta(order.eta_earliest_date, order.eta_latest_date)}</dd>
            </div>
            <div>
              <dt>{t('po.detail.suggestedShipDate')}</dt>
              <dd>{formatDate(order.suggested_ship_date)}</dd>
            </div>
            <div>
              <dt>{t('po.detail.suggestedDeliveryDate')}</dt>
              <dd>{formatDate(order.suggested_delivery_date)}</dd>
            </div>
            <div>
              <dt>{t('po.detail.schedule')}</dt>
              <dd>
                <span className={`purchase-order-schedule-badge ${scheduleBadgeClass[order.schedule_status]}`}>
                  {order.schedule_days_late === null
                    ? t(scheduleStatusKey[order.schedule_status])
                    : t(scheduleStatusKey[order.schedule_status], { days: order.schedule_days_late })}
                </span>
              </dd>
            </div>
            <div>
              <dt>{t('po.detail.total')}</dt>
              <dd>
                <Money value={order.total_amount} />
              </dd>
            </div>
            {order.notes ? (
              <div className="meta-wide">
                <dt>{t('po.detail.notes')}</dt>
                <dd>{order.notes}</dd>
              </div>
            ) : null}
          </dl>
          {thinking.steps.length > 0 ? <ThinkingSteps steps={thinking.steps} /> : null}
          <ErrorAlert error={actionError} />
          <DataTable caption={t('po.detail.linesCaption')}>
            <thead>
              <tr>
                <th scope="col">{t('po.detail.columnSku')}</th>
                <th scope="col">{t('po.detail.columnName')}</th>
                <th scope="col">{t('po.detail.columnOrdered')}</th>
                <th scope="col">{t('po.detail.columnReceived')}</th>
                <th scope="col">{t('po.detail.columnRemaining')}</th>
                <th scope="col">{t('po.detail.columnEta')}</th>
                <th scope="col">{t('po.detail.columnUnitCost')}</th>
                <th scope="col">{t('po.detail.columnLineTotal')}</th>
              </tr>
            </thead>
            <tbody>
              {order.lines.map((line) => (
                <tr key={line.id}>
                  <td><ProductLink productId={line.product_id}>{line.product_sku}</ProductLink></td>
                  <td>{line.product_name}</td>
                  <td>{formatQuantity(line.quantity_ordered)}</td>
                  <td>{formatQuantity(line.quantity_received)}</td>
                  <td>{formatQuantity(line.quantity_remaining)}</td>
                  <td>{marked(formatEta(line.eta_earliest_date, line.eta_latest_date), t(etaSourceKey[line.eta_source]))}</td>
                  <td>
                    <Money value={line.unit_cost} />
                  </td>
                  <td>
                    <Money value={line.line_total} />
                  </td>
                </tr>
              ))}
            </tbody>
          </DataTable>
          <PromisePanel order={order} satellite={!canManage} onUpdated={() => orderQuery.reload()} />
          <ShipmentsPanel order={order} satellite={!canManage} onUpdated={() => orderQuery.reload()} />
          <ChangePanel order={order} onUpdated={() => orderQuery.reload()} />
          <section className="page-section">
            <h2>{t('po.detail.receiptsTitle')}</h2>
            <FilterBar
              idPrefix="gr-"
              columns={receiptColumns}
              onChange={receiptFilters.onChange}
              onClear={receiptFilters.onClear}
              onClearAll={() => receipts.clearFilters(['warehouse_id'])}
            />
            {receiptsQuery.status === 'loading' ? <LoadingState label={t('po.detail.receiptsLoading')} /> : null}
            {receiptsQuery.status === 'error' ? <ErrorAlert error={receiptsQuery.error} /> : null}
            {receiptRows.data && receiptRows.data.length === 0 ? <EmptyState title={t('po.detail.receiptsEmpty')} /> : null}
            {receiptRows.data && receiptRows.data.length > 0 ? (
              <DataTable caption={t('po.detail.receiptsCaption')}>
                <thead>
                  <tr>
                    <th scope="col">{t('po.detail.columnReceipt')}</th>
                    <th scope="col">{t('po.detail.columnDelivered')}</th>
                    <th scope="col">{t('po.detail.columnReceivedAt')}</th>
                    <th scope="col">{t('po.detail.columnReceivedBy')}</th>
                    <th scope="col">{t('receive.column.mode')}</th>
                    <th scope="col">{t('po.detail.columnQuantity')}</th>
                  </tr>
                </thead>
                <tbody>
                  {receiptRows.data.map((receipt) => (
                    <ReceiptRows
                      key={receipt.id}
                      receipt={receipt}
                      canManage={canManage}
                      onChanged={() => {
                        orderQuery.reload()
                        receiptsQuery.reload()
                      }}
                    />
                  ))}
                </tbody>
              </DataTable>
            ) : null}
            <ListPager
              controlId="gr-page-size"
              ready={receiptsQuery.status === 'ready' && receiptsQuery.data !== null}
              page={receipts.page}
              size={receipts.size}
              total={receiptsQuery.data?.total ?? 0}
              onPage={receipts.setPage}
              onSize={receipts.setSize}
            />
          </section>
          <PrivateNotesPanel subject={{ kind: 'purchaseOrder', id: order.id }} />
          {canManage && receiveOpen ? (
            <ReceiveDialog
              order={order}
              warehouses={warehouses.data ?? []}
              initialShipment={linkedShipment}
              onOpenChange={(open) => {
                if (!open) dismissReceive()
              }}
              onReceived={() => {
                dismissReceive()
                orderQuery.reload()
                receiptsQuery.reload()
              }}
            />
          ) : null}
        </>
      ) : null}
    </div>
  )
}

function linkedShipmentId(order: PurchaseOrder, raw: string): number | null {
  if (!/^[1-9]\d*$/.test(raw)) return null
  const id = Number(raw)
  const match = order.shipments.find((item) => item.id === id && item.status === 'in_transit')
  return match === undefined ? null : id
}

function prefilledQuantities(lines: PurchaseOrder['lines'], shipment: Shipment | null): Record<number, number | null> {
  const initial: Record<number, number | null> = {}
  for (const line of lines) {
    if (line.quantity_remaining <= 0) continue
    const shipped = shipment?.lines.find((item) => item.purchase_order_line_id === line.id)
    initial[line.id] = shipped === undefined ? line.quantity_remaining : Math.min(shipped.quantity, line.quantity_remaining)
  }
  return initial
}

function ReceiveDialog({
  order,
  warehouses,
  initialShipment,
  onOpenChange,
  onReceived,
}: {
  order: PurchaseOrder
  warehouses: Warehouse[]
  initialShipment: Shipment | null
  onOpenChange: (open: boolean) => void
  onReceived: () => void
}) {
  const { t, fmt } = useI18n()
  const toaster = useToaster()
  const thinking = useThinking()
  const receivable = order.lines.filter((line) => line.quantity_remaining > 0)
  const linesKey = receivable.map((line) => `${line.id}:${line.quantity_remaining}`).join(',')
  const [quantities, setQuantities] = useState<Record<number, number | null>>(() => prefilledQuantities(receivable, initialShipment))
  const [rejectedQuantities, setRejectedQuantities] = useState<Record<number, number | null>>(() => {
    const initial: Record<number, number | null> = {}
    for (const line of receivable) initial[line.id] = 0
    return initial
  })
  const [sampleQuantities, setSampleQuantities] = useState<Record<number, number | null>>({})
  const [sampleDefects, setSampleDefects] = useState<Record<number, number | null>>({})
  const [reasonIds, setReasonIds] = useState<Record<number, number | null>>({})
  const [notesByLine, setNotesByLine] = useState<Record<number, string>>({})
  const [fieldErrors, setFieldErrors] = useState<Record<number, { code: string | null; note: string | null }>>({})
  const codes = useRejectionReasons()
  const receiver = useCurrentUser()
  const [warehouseId, setWarehouseId] = useState(String(order.warehouse_id))
  const [shipmentValue, setShipmentValue] = useState(initialShipment === null ? 'none' : String(initialShipment.id))
  const [shipmentDetail, setShipmentDetail] = useState<Shipment | null>(null)
  const [deliveredDate, setDeliveredDate] = useState(() => taipeiToday())
  const [notes, setNotes] = useState('')
  const [inspectionMode, setInspectionMode] = useState<InspectionMode>('full')
  const [resolved, setResolved] = useState<ResolvedReceivingMode | null>(null)
  const [error, setError] = useState<ErrorResponse | null>(null)
  const [saving, setSaving] = useState(false)
  const modeTouched = useRef(false)
  const prefillToken = useRef('')
  const options = warehouseOptions(warehouses, order)
  const samplePercent = resolved?.sample_percent ?? 10
  const allowedModes = inspectionModesAtLeast(resolved?.mode ?? 'full')

  useEffect(() => {
    const controller = new AbortController()
    void client
      .GET('/api/purchase-orders/{purchase_order_id}/receiving-mode', {
        params: { path: { purchase_order_id: order.id } },
        signal: controller.signal,
      })
      .then((result) => {
        if (controller.signal.aborted || !result.response.ok || result.data === undefined) return
        setResolved(result.data)
        if (!modeTouched.current) setInspectionMode(result.data.mode)
      })
      .catch(() => undefined)
    return () => controller.abort()
  }, [order.id])

  useEffect(() => {
    if (inspectionMode !== 'skip' || shipmentValue !== 'none') return
    const inTransit = order.shipments.filter((item) => item.status === 'in_transit')
    if (inTransit.length === 1) setShipmentValue(String(inTransit[0].id))
  }, [inspectionMode, order.shipments, shipmentValue])

  useEffect(() => {
    if (inspectionMode === 'full' || shipmentValue === 'none') {
      setShipmentDetail(null)
      return
    }
    const controller = new AbortController()
    void client
      .GET('/api/shipments/{shipment_id}', {
        params: { path: { shipment_id: Number(shipmentValue) } },
        signal: controller.signal,
      })
      .then((result) => {
        if (controller.signal.aborted || !result.response.ok || result.data === undefined) return
        setShipmentDetail(result.data)
      })
      .catch(() => undefined)
    return () => controller.abort()
  }, [inspectionMode, shipmentValue])

  useEffect(() => {
    if (inspectionMode !== 'sampling') {
      prefillToken.current = ''
      return
    }
    if (shipmentValue !== 'none' && shipmentDetail === null) return
    const token = `${shipmentValue}:${shipmentDetail?.id ?? 0}:${samplePercent}:${linesKey}`
    if (prefillToken.current === token) return
    prefillToken.current = token
    const nextQuantities: Record<number, number | null> = {}
    const nextSamples: Record<number, number | null> = {}
    const nextDefects: Record<number, number | null> = {}
    for (const line of receivable) {
      const shipped = shipmentDetail?.lines.find((item) => item.purchase_order_line_id === line.id)
      const quantity =
        shipped === undefined ? line.quantity_remaining : Math.min(shipped.quantity, line.quantity_remaining)
      nextQuantities[line.id] = quantity
      nextSamples[line.id] = suggestedSampleSize(quantity, samplePercent)
      nextDefects[line.id] = 0
    }
    setQuantities(nextQuantities)
    setSampleQuantities(nextSamples)
    setSampleDefects(nextDefects)
    setRejectedQuantities((current) => {
      const next = { ...current }
      for (const line of receivable) {
        const quantity = nextQuantities[line.id] ?? 0
        const rejected = next[line.id]
        if (rejected === undefined) next[line.id] = 0
        else if (rejected !== null && rejected > (quantity ?? 0)) next[line.id] = quantity
      }
      return next
    })
  }, [inspectionMode, linesKey, receivable, samplePercent, shipmentDetail, shipmentValue])

  async function postReceipt() {
    if (warehouseId !== String(order.warehouse_id)) {
      setError({ code: 'validation', message: t('receive.dialog.warehouseMismatch', { warehouse: order.warehouse_code }) })
      return
    }
    const shipmentId = shipmentValue === 'none' ? null : Number(shipmentValue)
    const lines: GoodsReceiptCreate['lines'] = []
    const nextErrors: Record<number, { code: string | null; note: string | null }> = {}
    let focus: { lineId: number; field: 'code' | 'note' } | null = null
    if (inspectionMode === 'skip') {
      if (shipmentId === null || shipmentDetail === null || shipmentDetail.id !== shipmentId) {
        setError({ code: 'validation', message: t('receive.dialog.skipNeedShipment') })
        return
      }
      if (shipmentDetail.lines.length === 0) {
        setError({ code: 'validation', message: t('receive.dialog.skipEmpty') })
        return
      }
      for (const line of shipmentDetail.lines) {
        lines.push({
          purchase_order_line_id: line.purchase_order_line_id,
          quantity: line.quantity,
          quantity_rejected: 0,
        })
      }
    } else {
      for (const line of receivable) {
        const quantity = quantities[line.id]
        if (quantity === null || quantity === undefined || !Number.isInteger(quantity) || quantity < 0 || quantity > line.quantity_remaining) {
          setError({
            code: 'validation',
            message: t('receive.dialog.quantityRange', { max: fmt.quantity(line.quantity_remaining), sku: line.product_sku }),
          })
          return
        }
        if (quantity === 0) continue
        const rejected = rejectedQuantities[line.id] ?? 0
        if (!Number.isInteger(rejected) || rejected < 0 || rejected > quantity) {
          setError({
            code: 'validation',
            message: t('receive.dialog.rejectedRange', { max: fmt.quantity(quantity), sku: line.product_sku }),
          })
          return
        }
        if (inspectionMode === 'sampling') {
          const sample = sampleQuantities[line.id]
          const defects = sampleDefects[line.id] ?? 0
          if (sample === null || sample === undefined || !Number.isInteger(sample) || sample < 1 || sample > quantity) {
            setError({ code: 'validation', message: t('receive.dialog.sampleRequired', { sku: line.product_sku }) })
            return
          }
          if (!Number.isInteger(defects) || defects < 0 || defects > sample) {
            setError({
              code: 'validation',
              message: t('receive.dialog.defectsRange', { max: fmt.quantity(sample), sku: line.product_sku }),
            })
            return
          }
          if (defects > 0 && rejected < defects) {
            setError({ code: 'validation', message: t('receive.dialog.defectsNeedRejected', { sku: line.product_sku }) })
            return
          }
        }
        const entry: GoodsReceiptCreate['lines'][number] = {
          purchase_order_line_id: line.id,
          quantity,
          quantity_rejected: rejected,
        }
        if (inspectionMode === 'sampling') {
          entry.sample_quantity = sampleQuantities[line.id] ?? undefined
          entry.sample_defects = sampleDefects[line.id] ?? 0
        }
        if (rejected > 0) {
          if (codes.status === 'error' || (codes.status === 'ready' && codes.items.length === 0) || codes.status === 'loading') {
            setFieldErrors({})
            return
          }
          const reasonId = reasonIds[line.id] ?? null
          const selected = codes.items.find((item) => item.id === reasonId) ?? null
          const note = (notesByLine[line.id] ?? '').trim()
          const codeMessage = selected === null ? t('receive.dialog.chooseCode') : null
          const noteMessage = selected?.requires_note && note.length === 0 ? t('receive.dialog.noteRequired') : null
          if (codeMessage !== null || noteMessage !== null) {
            nextErrors[line.id] = { code: codeMessage, note: noteMessage }
            focus ??= { lineId: line.id, field: codeMessage !== null ? 'code' : 'note' }
          } else if (selected !== null) {
            entry.rejection_reason_id = selected.id
            entry.rejection_note = blankToNull(note)
          }
        }
        if (nextErrors[line.id] === undefined) lines.push(entry)
      }
      if (focus !== null) {
        setFieldErrors(nextErrors)
        setError(null)
        focusRejectionField(focus.lineId, focus.field)
        return
      }
    }
    if (lines.length === 0) {
      setError({ code: 'validation', message: t('receive.dialog.quantityRequired') })
      return
    }
    const delivered = blankToNull(deliveredDate)
    setFieldErrors({})
    const body: GoodsReceiptCreate = { shipment_id: shipmentId, lines }
    if (inspectionMode !== 'full') body.inspection_mode = inspectionMode
    if (delivered !== null) body.delivered_date = delivered
    const note = blankToNull(notes)
    if (note !== null) body.notes = note
    const quantity = lines.reduce((total, line) => total + line.quantity, 0)
    setSaving(true)
    const result = await thinking.run(receiveGoodsSteps({ quantity }), () =>
      settle<GoodsReceipt>(
        client.POST('/api/purchase-orders/{purchase_order_id}/receipts', {
          params: { path: { purchase_order_id: order.id } },
          body,
        }),
      ),
    )
    setSaving(false)
    if ('error' in result) {
      setError(result.error)
      return
    }
    toaster.success(t('receive.dialog.toastTitle'), { description: result.data.receipt_number })
    onReceived()
  }

  const skipReady = inspectionMode === 'skip' && shipmentDetail !== null && shipmentDetail.lines.length > 0
  const postLabel = inspectionMode === 'skip' ? t('receive.dialog.skipPost') : t('receive.dialog.post')

  return (
    <Dialog open onOpenChange={onOpenChange}>
      <DialogBackdrop />
      <DialogContent className="form-dialog form-dialog-wide">
        <DialogTitle>{t('receive.dialog.title')}</DialogTitle>
        <DialogDescription>{t('receive.dialog.description')}</DialogDescription>
        <form
          className="form-grid"
          noValidate
          onSubmit={(event) => {
            event.preventDefault()
            void postReceipt()
          }}
        >
          {resolved ? <p>{receivingStatus(t, resolved)}</p> : null}
          <ChoiceField
            label={t('receive.mode.label')}
            value={inspectionMode}
            onValueChange={(next) => {
              if (next !== 'full' && next !== 'sampling' && next !== 'skip') return
              if (!allowedModes.includes(next)) return
              modeTouched.current = true
              setInspectionMode(next)
            }}
            options={allowedModes.map((mode) => ({ value: mode, label: t(inspectionModeKey[mode]) }))}
          />
          <ChoiceField
            label={t('receive.dialog.warehouse')}
            value={warehouseId}
            onValueChange={(next) => setWarehouseId(next ?? String(order.warehouse_id))}
            options={options}
          />
          <ChoiceField
            label={t('receive.dialog.shipment')}
            value={shipmentValue}
            onValueChange={(next) => setShipmentValue(next ?? 'none')}
            options={shipmentChoices(order)}
          />
          <TextField label={t('receive.dialog.deliveredDate')} type="date" value={deliveredDate} onValueChange={setDeliveredDate} />
          <Field>
            <FieldLabel>{t('receive.dialog.receivedBy')}</FieldLabel>
            <p>{receiver.display_name}</p>
          </Field>
          <Field>
            <FieldLabel>{t('receive.dialog.notes')}</FieldLabel>
            <Textarea value={notes} onValueChange={setNotes} />
          </Field>
          {inspectionMode === 'skip' ? (
            shipmentDetail === null ? (
              <p>{t('receive.dialog.skipNeedShipment')}</p>
            ) : (
              <DataTable caption={t('receive.dialog.shipment')}>
                <thead>
                  <tr>
                    <th scope="col">{t('po.detail.columnSku')}</th>
                    <th scope="col">{t('po.detail.columnQuantity')}</th>
                  </tr>
                </thead>
                <tbody>
                  {shipmentDetail.lines.map((line) => (
                    <tr key={line.id}>
                      <td>{line.product_sku}</td>
                      <td>{formatQuantity(line.quantity)}</td>
                    </tr>
                  ))}
                </tbody>
              </DataTable>
            )
          ) : (
            <>
              {receivable.length === 0 ? <EmptyState title={t('receive.dialog.empty')} /> : null}
              {receivable.map((line) => {
                const quantity = quantities[line.id] ?? 0
                const rejected = rejectedQuantities[line.id] ?? 0
                const lineErrors = fieldErrors[line.id]
                return (
                  <div className="card" key={line.id}>
                    <h3>{t('common.codeName', { code: line.product_sku, name: line.product_name })}</h3>
                    <p>{t('receive.dialog.remaining', { quantity: formatQuantity(line.quantity_remaining) })}</p>
                    <IntegerField
                      label={t('receive.dialog.quantityFor', { sku: line.product_sku })}
                      value={quantities[line.id] ?? null}
                      min={0}
                      max={line.quantity_remaining}
                      onValueChange={(next) => {
                        setQuantities((current) => ({ ...current, [line.id]: next }))
                        setRejectedQuantities((current) => {
                          const currentRejected = current[line.id]
                          if (next === null || currentRejected === null || currentRejected === undefined || currentRejected <= next) return current
                          return { ...current, [line.id]: next }
                        })
                      }}
                    />
                    <IntegerField
                      label={t('receive.dialog.rejectedFor', { sku: line.product_sku })}
                      value={rejectedQuantities[line.id] ?? null}
                      min={0}
                      max={quantities[line.id] ?? 0}
                      onValueChange={(next) => setRejectedQuantities((current) => ({ ...current, [line.id]: next }))}
                    />
                    {rejected !== null && rejected > 0 ? (
                      <RejectionCodeFields
                        sku={line.product_sku}
                        lineId={line.id}
                        codes={codes}
                        reasonId={reasonIds[line.id] ?? null}
                        note={notesByLine[line.id] ?? ''}
                        codeError={lineErrors?.code ?? null}
                        noteError={lineErrors?.note ?? null}
                        onReasonId={(reasonId) => {
                          setReasonIds((current) => ({ ...current, [line.id]: reasonId }))
                          setFieldErrors((current) => ({ ...current, [line.id]: { code: null, note: current[line.id]?.note ?? null } }))
                        }}
                        onNote={(note) => {
                          setNotesByLine((current) => ({ ...current, [line.id]: note }))
                          setFieldErrors((current) => ({ ...current, [line.id]: { code: current[line.id]?.code ?? null, note: null } }))
                        }}
                      />
                    ) : null}
                    {inspectionMode === 'sampling' ? (
                      <>
                        <p>{t('receive.dialog.suggestedSample', { n: fmt.quantity(suggestedSampleSize(quantity ?? 0, samplePercent)) })}</p>
                        <IntegerField
                          label={t('receive.dialog.sampleFor', { sku: line.product_sku })}
                          value={sampleQuantities[line.id] ?? null}
                          min={1}
                          max={quantity ?? undefined}
                          onValueChange={(next) => setSampleQuantities((current) => ({ ...current, [line.id]: next }))}
                        />
                        <IntegerField
                          label={t('receive.dialog.defectsFor', { sku: line.product_sku })}
                          value={sampleDefects[line.id] ?? null}
                          min={0}
                          max={sampleQuantities[line.id] ?? 0}
                          onValueChange={(next) => {
                            setSampleDefects((current) => ({ ...current, [line.id]: next }))
                            if (next !== null && next > 0) {
                              setRejectedQuantities((current) => {
                                const rejected = current[line.id] ?? 0
                                if (rejected !== null && rejected >= next) return current
                                return { ...current, [line.id]: next }
                              })
                            }
                          }}
                        />
                      </>
                    ) : null}
                  </div>
                )
              })}
            </>
          )}
          {thinking.steps.length > 0 ? <ThinkingSteps steps={thinking.steps} /> : null}
          <ErrorAlert error={error ?? (codes.status === 'error' ? codes.error : null)} />
          <div className="form-actions">
            <DialogClose type="button">{t('receive.dialog.cancel')}</DialogClose>
            <button
              className="solid-button"
              type="submit"
              disabled={saving || (inspectionMode === 'skip' ? !skipReady : receivable.length === 0)}
            >
              {saving ? t('receive.dialog.posting') : postLabel}
            </button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  )
}

function ReceiptRows({
  receipt,
  canManage,
  onChanged,
}: {
  receipt: GoodsReceiptSummary
  canManage: boolean
  onChanged: () => void
}) {
  const { t } = useI18n()
  return (
    <>
      <tr>
        <td>{receipt.receipt_number}</td>
        <td>{formatDate(receipt.delivered_date)}</td>
        <td>{formatDateTime(receipt.received_at)}</td>
        <td>{receipt.received_by}</td>
        <td>
          <span className={`badge badge-${receipt.inspection_mode}`}>{t(inspectionModeKey[receipt.inspection_mode])}</span>
        </td>
        <td>{formatQuantity(receipt.total_quantity)}</td>
      </tr>
      {receipt.inspection_mode === 'full' ? null : (
        <ReceiptFollowUp summary={receipt} canManage={canManage} onChanged={onChanged} />
      )}
    </>
  )
}

function ReceiptFollowUp({
  summary,
  canManage,
  onChanged,
}: {
  summary: GoodsReceiptSummary
  canManage: boolean
  onChanged: () => void
}) {
  const { t } = useI18n()
  const detail = useApi(
    (signal) =>
      client.GET('/api/goods-receipts/{goods_receipt_id}', {
        params: { path: { goods_receipt_id: summary.id } },
        signal,
      }),
    [summary.id],
  )
  const [open, setOpen] = useState(false)
  const receipt = detail.data
  return (
    <tr>
      <td colSpan={6}>
        {detail.status === 'error' ? <ErrorAlert error={detail.error} /> : null}
        {receipt ? (
          <>
            {receipt.corrections.length === 0 ? <p>{t('receive.correction.none')}</p> : (
              <ul>
                {receipt.corrections.map((correction) => (
                  <li key={correction.id}>
                    {correction.kind === 'rejection' ? t('receive.correction.rejection') : t('receive.correction.shortage')}
                    {' '}
                    {formatQuantity(correction.quantity)}
                    {correction.reason === null ? null : <>{' '}{correction.reason}</>}
                    {' '}
                    {correction.created_by_display_name}
                  </li>
                ))}
              </ul>
            )}
            {canManage ? (
              <Button onClick={() => setOpen(true)}>{t('receive.correction.open')}</Button>
            ) : null}
            {open ? (
              <ReceiptCorrectionDialog
                receipt={receipt}
                onOpenChange={setOpen}
                onSaved={() => {
                  setOpen(false)
                  detail.reload()
                  onChanged()
                }}
              />
            ) : null}
          </>
        ) : null}
      </td>
    </tr>
  )
}

function shipmentChoices(order: PurchaseOrder): { value: string; label: string }[] {
  return [
    { value: 'none', label: '\u2014' },
    ...order.shipments
      .filter((shipment) => shipment.status === 'in_transit')
      .map((shipment) => ({ value: String(shipment.id), label: shipment.shipment_number })),
  ]
}

function warehouseOptions(warehouses: Warehouse[], order: PurchaseOrder): { value: string; label: string }[] {
  const options = warehouses
    .filter((warehouse) => warehouse.is_active || warehouse.id === order.warehouse_id)
    .map((warehouse) => ({ value: String(warehouse.id), label: `${warehouse.code} ${warehouse.name}` }))
  if (!options.some((option) => option.value === String(order.warehouse_id))) {
    options.unshift({ value: String(order.warehouse_id), label: order.warehouse_code })
  }
  return options
}

function PromisePanel({
  order,
  satellite,
  onUpdated,
}: {
  order: PurchaseOrder
  satellite: boolean
  onUpdated: () => void
}) {
  const { t } = useI18n()
  const thinking = useThinking()
  const [dates, setDates] = useState<Record<number, string>>({})
  const [error, setError] = useState<ErrorResponse | null>(null)
  const [saving, setSaving] = useState(false)
  const openLines = order.lines.filter((line) => line.promised_date === null)

  async function confirm() {
    const lines = openLines.flatMap((line) => {
      const promised = (dates[line.id] ?? '').trim()
      if (promised.length === 0) return []
      return [{ purchase_order_line_id: line.id, promised_date: promised }]
    })
    if (lines.length === 0) {
      setError({ code: 'validation', message: t('po.promise.dateRequired') })
      return
    }
    const body: PromiseConfirmation = { lines }
    setSaving(true)
    const result = await thinking.run(promiseConfirmationSteps({ poNumber: order.po_number, lineCount: lines.length }), () =>
      settle<PurchaseOrder>(
        client.POST('/api/purchase-orders/{purchase_order_id}/promise', {
          params: { path: { purchase_order_id: order.id } },
          body,
        }),
      ),
    )
    setSaving(false)
    if ('error' in result) {
      setError(result.error)
      return
    }
    onUpdated()
  }

  return (
    <section className="page-section">
      <h2>{t('po.promise.title')}</h2>
      <p>
        {t('po.promise.statusLabel')} <strong>{t(promiseStatusKey[order.promise_status])}</strong>
      </p>
      <DataTable caption={t('po.promise.caption')}>
        <thead>
          <tr>
            <th scope="col">{t('po.promise.columnSku')}</th>
            <th scope="col">{t('po.promise.columnPromisedDate')}</th>
            <th scope="col">{t('po.promise.columnInTransit')}</th>
            {satellite ? <th scope="col">{t('po.promise.columnDate')}</th> : null}
          </tr>
        </thead>
        <tbody>
          {order.lines.map((line) => (
            <tr key={line.id}>
              <td>{line.product_sku}</td>
              <td>{line.promised_date === null ? t('enums.promiseStatus.unconfirmed') : formatDate(line.promised_date)}</td>
              <td>{formatQuantity(line.quantity_in_transit)}</td>
              {satellite ? (
                <td>
                  {line.promised_date === null ? (
                    <TextField
                      label={t('po.promise.dateFor', { sku: line.product_sku })}
                      type="date"
                      value={dates[line.id] ?? ''}
                      onValueChange={(value) => setDates((current) => ({ ...current, [line.id]: value }))}
                    />
                  ) : null}
                </td>
              ) : null}
            </tr>
          ))}
        </tbody>
      </DataTable>
      {satellite && openLines.length > 0 ? (
        <Button data-variant="solid" onClick={() => void confirm()} disabled={saving}>
          {saving ? t('po.promise.confirming') : t('po.promise.confirm')}
        </Button>
      ) : null}
      {thinking.steps.length > 0 ? <ThinkingSteps steps={thinking.steps} /> : null}
      <ErrorAlert error={error} />
    </section>
  )
}

function ShipmentsPanel({
  order,
  satellite,
  onUpdated,
}: {
  order: PurchaseOrder
  satellite: boolean
  onUpdated: () => void
}) {
  const { t } = useI18n()
  const thinking = useThinking()
  const [open, setOpen] = useState(false)
  const [error, setError] = useState<ErrorResponse | null>(null)
  const canCreate = satellite && (order.status === 'submitted' || order.status === 'partially_received')

  async function cancel(shipment: ShipmentSummary) {
    setError(null)
    const result = await settle<Shipment>(
      client.POST('/api/shipments/{shipment_id}/cancel', {
        params: { path: { shipment_id: shipment.id } },
      }),
    )
    if ('error' in result) {
      setError(result.error)
      return
    }
    onUpdated()
  }

  return (
    <section className="page-section">
      <div className="page-header">
        <h2>{t('po.shipment.title')}</h2>
        {canCreate ? (
          <Button data-variant="solid" onClick={() => setOpen(true)}>
            {t('po.shipment.create')}
          </Button>
        ) : null}
      </div>
      {order.shipments.length === 0 ? <EmptyState title={t('po.shipment.empty')} /> : null}
      {order.shipments.length > 0 ? (
        <DataTable caption={t('po.shipment.caption')}>
          <thead>
            <tr>
              <th scope="col">{t('po.shipment.columnNumber')}</th>
              <th scope="col">{t('po.shipment.columnStatus')}</th>
              <th scope="col">{t('po.shipment.columnShippingMethod')}</th>
              <th scope="col">{t('po.shipment.columnShipped')}</th>
              <th scope="col">{t('po.shipment.columnExpectedArrival')}</th>
              <th scope="col">{t('po.shipment.columnTracking')}</th>
              {satellite ? (
                <th scope="col">
                  <span className="sr-only">{t('po.shipment.actions')}</span>
                </th>
              ) : null}
            </tr>
          </thead>
          <tbody>
            {order.shipments.map((shipment) => (
              <tr key={shipment.id}>
                <td>{shipment.shipment_number}</td>
                <td>
                  <ShipmentStatusBadge status={shipment.status} />
                </td>
                <td>{shipment.shipping_method_name}</td>
                <td>{formatDate(shipment.shipped_date)}</td>
                <td>{formatEta(shipment.eta_earliest_date, shipment.eta_latest_date)}</td>
                <td>{textOrDash(shipment.tracking_ref)}</td>
                {satellite ? (
                  <td className="row-actions">
                    {shipment.status === 'in_transit' ? (
                      <Button onClick={() => void cancel(shipment)}>{t('po.shipment.cancel')}</Button>
                    ) : null}
                  </td>
                ) : null}
              </tr>
            ))}
          </tbody>
        </DataTable>
      ) : null}
      {thinking.steps.length > 0 ? <ThinkingSteps steps={thinking.steps} /> : null}
      <ErrorAlert error={error} />
      {open ? (
        <ShipmentDialog
          order={order}
          run={thinking.run}
          onOpenChange={(next) => {
            if (!next) setOpen(false)
          }}
          onCreated={() => {
            setOpen(false)
            onUpdated()
          }}
        />
      ) : null}
    </section>
  )
}

function ShipmentDialog({
  order,
  run,
  onOpenChange,
  onCreated,
}: {
  order: PurchaseOrder
  run: ThinkRun
  onOpenChange: (open: boolean) => void
  onCreated: () => void
}) {
  const { t } = useI18n()
  const methods = useApi(
    (signal) => fetchAllPages((window, next) => client.GET('/api/shipping-methods', { params: { query: window }, signal: next }), signal),
    [],
  )
  const [methodId, setMethodId] = useState<string | null>(null)
  const [shippedDate, setShippedDate] = useState('')
  const [tracking, setTracking] = useState('')
  const [notes, setNotes] = useState('')
  const [quantities, setQuantities] = useState<Record<number, number | null>>({})
  const [error, setError] = useState<ErrorResponse | null>(null)
  const [saving, setSaving] = useState(false)
  const active = (methods.data ?? []).filter((method) => method.is_active)
  const method = active.find((item) => String(item.id) === methodId)
  const earliest = method && shippedDate.trim() !== '' ? addCalendarDays(shippedDate, method.transit_days_min) : null
  const latest = method && shippedDate.trim() !== '' ? addCalendarDays(shippedDate, method.transit_days_max) : null

  async function postShipment() {
    if (methodId === null) {
      setError({ code: 'validation', message: t('po.shipment.methodRequired') })
      return
    }
    if (shippedDate.trim() === '') {
      setError({ code: 'validation', message: t('po.shipment.dateRequired') })
      return
    }
    if (shippedDate > taipeiToday()) {
      setError({ code: 'validation', message: t('po.shipment.dateAfterToday') })
      return
    }
    const lines: ShipmentCreate['lines'] = []
    for (const line of order.lines) {
      const quantity = quantities[line.id]
      if (quantity === null || quantity === undefined) continue
      if (!Number.isInteger(quantity) || quantity <= 0) {
        setError({ code: 'validation', message: t('po.shipment.quantityAboveZero', { sku: line.product_sku }) })
        return
      }
      lines.push({ purchase_order_line_id: line.id, quantity })
    }
    if (lines.length === 0) {
      setError({ code: 'validation', message: t('po.shipment.quantityRequired') })
      return
    }
    const body: ShipmentCreate = {
      shipping_method_id: Number(methodId),
      shipped_date: shippedDate,
      lines,
    }
    const trackingRef = blankToNull(tracking)
    const note = blankToNull(notes)
    if (trackingRef !== null) body.tracking_ref = trackingRef
    if (note !== null) body.notes = note
    const openLineCount = order.lines.filter((line) => line.quantity_remaining > 0).length
    setSaving(true)
    const result = await run(createShipmentSteps({ poNumber: order.po_number, openLineCount }), () =>
      settle<Shipment>(
        client.POST('/api/purchase-orders/{purchase_order_id}/shipments', {
          params: { path: { purchase_order_id: order.id } },
          body,
        }),
      ),
    )
    setSaving(false)
    if ('error' in result) {
      setError(result.error)
      return
    }
    onCreated()
  }

  return (
    <FormDialog
      open
      title={t('po.shipment.dialogTitle')}
      description={t('po.shipment.dialogDescription')}
      error={error}
      saving={saving}
      submitLabel={t('po.shipment.submit')}
      onOpenChange={onOpenChange}
      onSubmit={() => {
        void postShipment()
      }}
    >
      {methods.status === 'loading' ? <LoadingState label={t('po.shipment.loadingMethods')} /> : null}
      <ErrorAlert error={methods.status === 'error' ? methods.error : null} />
      <ChoiceField
        label={t('po.shipment.shippingMethod')}
        value={methodId}
        onValueChange={setMethodId}
        options={active.map((item) => ({ value: String(item.id), label: item.name }))}
        placeholder={t('po.shipment.chooseMethod')}
      />
      <TextField label={t('po.shipment.shippedDate')} type="date" value={shippedDate} onValueChange={setShippedDate} />
      <p>{etaPreview(earliest, latest)}</p>
      <TextField label={t('po.shipment.tracking')} value={tracking} onValueChange={setTracking} autoComplete="off" />
      <Field>
        <FieldLabel>{t('po.shipment.notes')}</FieldLabel>
        <Textarea value={notes} onValueChange={setNotes} />
      </Field>
      {order.lines.map((line) => (
        <IntegerField
          key={line.id}
          label={t('po.shipment.quantityFor', { sku: line.product_sku })}
          value={quantities[line.id] ?? null}
          min={0}
          onValueChange={(quantity) => setQuantities((current) => ({ ...current, [line.id]: quantity }))}
        />
      ))}
    </FormDialog>
  )
}

function ChangePanel({ order, onUpdated }: { order: PurchaseOrder; onUpdated: () => void }) {
  const { t } = useI18n()
  const user = useCurrentUser()
  const thinking = useThinking()
  const list = useListQuery('cr')
  const [proposeOpen, setProposeOpen] = useState(false)
  const [error, setError] = useState<ErrorResponse | null>(null)
  const fields = list.many('field')
  const statuses = list.many('status')
  const roles = list.many('proposed_by_role')
  const supplierIds = list.many('supplier_id')
  const requests = useApi(
    (signal) =>
      client.GET('/api/purchase-orders/{purchase_order_id}/change-requests', {
        params: {
          path: { purchase_order_id: order.id },
          query: {
            field: picked(fields, changeFieldValues),
            status: picked(statuses, changeStatusValues),
            proposed_by_role: picked(roles, roleValues),
            supplier_id: numberParams(supplierIds),
            limit: list.limit,
            offset: list.offset,
          },
        },
        signal,
      }),
    [order.id, fields.join(','), statuses.join(','), roles.join(','), supplierIds.join(','), list.limit, list.offset],
  )
  const rows = itemState(requests)
  const filters = bindFilters(list, [])
  const columns: FilterColumn[] = [
    {
      id: 'field',
      label: t('po.change.columnField'),
      multiple: true,
      options: labelledOptions(changeFieldValues, (value) => t(changeFieldKey[value])),
      selected: fields,
    },
    {
      id: 'status',
      label: t('po.change.columnStatus'),
      multiple: true,
      options: labelledOptions(changeStatusValues, (value) => t(changeRequestStatusKey[value])),
      selected: statuses,
    },
    {
      id: 'proposed_by_role',
      label: t('po.change.columnProposedBy'),
      multiple: true,
      options: labelledOptions(roleValues, (value) => t(userRoleKey[value])),
      selected: roles,
    },
    ...(user.role === 'core'
      ? [
          {
            id: 'supplier_id',
            label: t('po.list.columnSupplier'),
            multiple: true,
            options: [{ value: String(order.supplier_id), label: order.supplier_name }],
            selected: supplierIds,
          },
        ]
      : []),
  ]

  async function decide(request: ChangeRequest, action: 'accept' | 'reject' | 'withdraw') {
    setError(null)
    const result =
      action === 'accept'
        ? await thinking.run(acceptChangeRequestSteps({ poNumber: request.po_number, field: request.field }), () =>
            settle<ChangeRequest>(
              client.POST('/api/change-requests/{change_request_id}/accept', {
                params: { path: { change_request_id: request.id } },
                body: {} satisfies ChangeDecision,
              }),
            ),
          )
        : action === 'reject'
          ? await settle<ChangeRequest>(
              client.POST('/api/change-requests/{change_request_id}/reject', {
                params: { path: { change_request_id: request.id } },
                body: {} satisfies ChangeDecision,
              }),
            )
          : await settle<ChangeRequest>(
              client.POST('/api/change-requests/{change_request_id}/withdraw', {
                params: { path: { change_request_id: request.id } },
              }),
            )
    if ('error' in result) {
      setError(result.error)
      return
    }
    requests.reload()
    onUpdated()
  }

  return (
    <section className="page-section">
      <div className="page-header">
        <h2>{t('po.change.title')}</h2>
        <Button onClick={() => setProposeOpen(true)}>{t('po.change.propose')}</Button>
      </div>
      <FilterBar
        idPrefix="cr-"
        columns={columns}
        onChange={filters.onChange}
        onClear={filters.onClear}
        onClearAll={() => list.clearFilters(['field', 'status', 'proposed_by_role', 'supplier_id'])}
      />
      <QueryGate query={rows} loading={t('po.change.loading')}>
        {(items) =>
          items.length === 0 ? (
            <EmptyState title={t('po.change.empty')} />
          ) : (
            <DataTable caption={t('po.change.caption')}>
              <thead>
                <tr>
                  <th scope="col">{t('po.change.columnField')}</th>
                  <th scope="col">{t('po.change.columnOld')}</th>
                  <th scope="col">{t('po.change.columnNew')}</th>
                  <th scope="col">{t('po.change.columnReason')}</th>
                  <th scope="col">{t('po.change.columnStatus')}</th>
                  <th scope="col">{t('po.change.columnProposedBy')}</th>
                  <th scope="col">
                    <span className="sr-only">{t('po.change.actions')}</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {items.map((request) => {
                  const pending = request.status === 'pending'
                  const own = request.proposed_by_role === user.role
                  return (
                    <tr key={request.id}>
                      <td>{t(changeFieldKey[request.field])}</td>
                      <td>{request.old_value}</td>
                      <td>{request.new_value}</td>
                      <td>{request.reason}</td>
                      <td>
                        <ChangeRequestStatusBadge status={request.status} />
                      </td>
                      <td>{t(userRoleKey[request.proposed_by_role])}</td>
                      <td className="row-actions">
                        {pending && !own ? (
                          <>
                            <Button onClick={() => void decide(request, 'accept')}>{t('po.change.accept')}</Button>
                            <Button onClick={() => void decide(request, 'reject')}>{t('po.change.reject')}</Button>
                          </>
                        ) : null}
                        {pending && own ? (
                          <Button onClick={() => void decide(request, 'withdraw')}>{t('po.change.withdraw')}</Button>
                        ) : null}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </DataTable>
          )
        }
      </QueryGate>
      <ListPager
        controlId="cr-page-size"
        ready={requests.status === 'ready' && requests.data !== null}
        page={list.page}
        size={list.size}
        total={requests.data?.total ?? 0}
        onPage={list.setPage}
        onSize={list.setSize}
      />
      {thinking.steps.length > 0 ? <ThinkingSteps steps={thinking.steps} /> : null}
      <ErrorAlert error={error} />
      {proposeOpen ? (
        <ChangeDialog
          order={order}
          onOpenChange={(next) => {
            if (!next) setProposeOpen(false)
          }}
          onSaved={() => {
            setProposeOpen(false)
            requests.reload()
          }}
        />
      ) : null}
    </section>
  )
}

function ChangeDialog({
  order,
  onOpenChange,
  onSaved,
}: {
  order: PurchaseOrder
  onOpenChange: (open: boolean) => void
  onSaved: () => void
}) {
  const { t } = useI18n()
  const [lineId, setLineId] = useState<string | null>(null)
  const [field, setField] = useState<string | null>(null)
  const [newValue, setNewValue] = useState('')
  const [reason, setReason] = useState('')
  const [error, setError] = useState<ErrorResponse | null>(null)
  const [saving, setSaving] = useState(false)

  async function save() {
    if (lineId === null || !isChangeField(field)) {
      setError({ code: 'validation', message: t('po.change.lineRequired') })
      return
    }
    if (newValue.trim().length === 0 || reason.trim().length === 0) {
      setError({ code: 'validation', message: t('po.change.valueRequired') })
      return
    }
    const body: ChangeRequestCreate = {
      purchase_order_line_id: Number(lineId),
      field,
      new_value: newValue.trim(),
      reason: reason.trim(),
    }
    setSaving(true)
    const result = await settle<ChangeRequest>(
      client.POST('/api/purchase-orders/{purchase_order_id}/change-requests', {
        params: { path: { purchase_order_id: order.id } },
        body,
      }),
    )
    setSaving(false)
    if ('error' in result) {
      setError(result.error)
      return
    }
    onSaved()
  }

  return (
    <FormDialog
      open
      title={t('po.change.dialogTitle')}
      description={t('po.change.dialogDescription')}
      error={error}
      saving={saving}
      submitLabel={t('po.change.submit')}
      onOpenChange={onOpenChange}
      onSubmit={() => {
        void save()
      }}
    >
      <ChoiceField
        label={t('po.change.line')}
        value={lineId}
        onValueChange={setLineId}
        options={order.lines.map((line) => ({ value: String(line.id), label: `${line.product_sku} ${line.product_name}` }))}
        placeholder={t('po.change.chooseLine')}
      />
      <ChoiceField
        label={t('po.change.field')}
        value={field}
        onValueChange={setField}
        options={changeFieldValues.map((value) => ({ value, label: t(changeFieldKey[value]) }))}
        placeholder={t('po.change.chooseField')}
      />
      <TextField label={t('po.change.newValue')} value={newValue} onValueChange={setNewValue} />
      <Field>
        <FieldLabel>{t('po.change.reason')}</FieldLabel>
        <Textarea value={reason} onValueChange={setReason} />
      </Field>
    </FormDialog>
  )
}
