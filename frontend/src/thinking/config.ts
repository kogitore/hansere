import type { MessageKey, PluralKey } from '../i18n/catalog.ts'
import { formattersFor } from '../i18n/format.ts'
import { currentLocale, t, tn } from '../i18n/runtime.ts'

export type ThinkingStep = {
  id: string
  text: string
  delayMs: number
}

const verifyDelayMs = 800
const workspaceDelayMs = 2000
const ordersDelayMs = 1200
const submitDelayMs = 1400
const receiveDelayMs = 1000
const promiseDelayMs = 900
const shipmentDelayMs = 1600
const acceptDelayMs = 700
const textRevealDelayMs = 1200
const blockRevealDelayMs = 700

const thinkingStorageKey = 'hansere.thinking'

function storedOff(): boolean {
  try {
    return localStorage.getItem(thinkingStorageKey) === 'off'
  } catch {
    return false
  }
}

function reducedMotion(): boolean {
  try {
    return window.matchMedia('(prefers-reduced-motion: reduce)').matches
  } catch {
    return false
  }
}

export type ThinkingState = 'on' | 'off-build' | 'off-reduced-motion' | 'off-user'

export function thinkingState(): ThinkingState {
  if (import.meta.env.VITE_THINKING === 'off') return 'off-build'
  if (reducedMotion()) return 'off-reduced-motion'
  if (storedOff()) return 'off-user'
  return 'on'
}

export function thinkingEnabled(): boolean {
  return thinkingState() === 'on'
}

const thinkingListeners = new Set<() => void>()

export function subscribeThinking(listener: () => void): () => void {
  thinkingListeners.add(listener)
  return () => {
    thinkingListeners.delete(listener)
  }
}

export function setThinkingEnabled(enabled: boolean): void {
  try {
    if (enabled) localStorage.removeItem(thinkingStorageKey)
    else localStorage.setItem(thinkingStorageKey, 'off')
  } catch {
    return
  }
  for (const listener of thinkingListeners) listener()
}

function delay(ms: number): number {
  return thinkingEnabled() ? ms : 0
}

export function textRevealMs(): number {
  return delay(textRevealDelayMs)
}

export function blockRevealMs(): number {
  return delay(blockRevealDelayMs)
}

function qty(value: number): string {
  return formattersFor(currentLocale()).quantity(value)
}

function money(value: string): string {
  return formattersFor(currentLocale()).money(value)
}

function plural(count: number): 'one' | 'other' {
  return new Intl.PluralRules(currentLocale()).select(count) === 'one' ? 'one' : 'other'
}

function counted(key: PluralKey, count: number): string {
  return tn(key, count, { n: qty(count) })
}

function countedFor(key: PluralKey, count: number, name: string | null): string {
  if (name === null) return counted(key, count)
  const named = `${key}For` as PluralKey
  return tn(named, count, { n: qty(count), name })
}

const shippingModeKey: Record<string, MessageKey> = {
  truck: 'enums.shippingMode.truck',
  courier: 'enums.shippingMode.courier',
  sea: 'enums.shippingMode.sea',
  air: 'enums.shippingMode.air',
  pickup: 'enums.shippingMode.pickup',
}

const changeFieldKey: Record<string, MessageKey> = {
  promised_date: 'enums.changeField.promised_date',
  quantity_ordered: 'enums.changeField.quantity_ordered',
  unit_cost: 'enums.changeField.unit_cost',
}

const certificateStatusKey: Record<string, MessageKey> = {
  valid: 'enums.certificateStatus.valid',
  expiring: 'enums.certificateStatus.expiring',
  expired: 'enums.certificateStatus.expired',
}

function labelled(map: Record<string, MessageKey>, value: string): string {
  const key = map[value]
  return key === undefined ? value : t(key)
}

export function loginSteps(input: { displayName: string; purchaseOrderCount: number }): ThinkingStep[] {
  return [
    { id: 'verify', text: t('thinking.login.verify'), delayMs: delay(verifyDelayMs) },
    { id: 'workspace', text: t('thinking.login.workspace', { name: input.displayName }), delayMs: delay(workspaceDelayMs) },
    { id: 'orders', text: counted('thinking.login.orders', input.purchaseOrderCount), delayMs: delay(ordersDelayMs) },
  ]
}

export function submitPurchaseOrderSteps(input: { poNumber: string }): ThinkingStep[] {
  return [{ id: 'submit', text: t('thinking.submit.order', { poNumber: input.poNumber }), delayMs: delay(submitDelayMs) }]
}

export function receiveGoodsSteps(input: { quantity: number }): ThinkingStep[] {
  return [{ id: 'receive', text: t('thinking.receive.record', { n: qty(input.quantity) }), delayMs: delay(receiveDelayMs) }]
}

export function promiseConfirmationSteps(input: { poNumber: string; lineCount: number }): ThinkingStep[] {
  return [
    {
      id: 'promise',
      text: tn('thinking.promise.lines', input.lineCount, { n: qty(input.lineCount), poNumber: input.poNumber }),
      delayMs: delay(promiseDelayMs),
    },
  ]
}

export function createShipmentSteps(input: { poNumber: string; openLineCount: number }): ThinkingStep[] {
  return [
    {
      id: 'shipment',
      text: tn('thinking.shipment.openLines', input.openLineCount, { n: qty(input.openLineCount), poNumber: input.poNumber }),
      delayMs: delay(shipmentDelayMs),
    },
  ]
}

export function acceptChangeRequestSteps(input: { poNumber: string; field: string }): ThinkingStep[] {
  return [
    {
      id: 'accept',
      text: t('thinking.change.apply', { field: labelled(changeFieldKey, input.field), poNumber: input.poNumber }),
      delayMs: delay(acceptDelayMs),
    },
  ]
}

const scorecardCountDelayMs = 1200
const scorecardRankDelayMs = 800

const scorecardCountKey = {
  one: {
    one: 'thinking.scorecard.count_one_one',
    other: 'thinking.scorecard.count_one_other',
  },
  other: {
    one: 'thinking.scorecard.count_other_one',
    other: 'thinking.scorecard.count_other_other',
  },
} as const

export function scorecardSteps(input: { supplierNames: readonly string[]; deliveryCount: number }): ThinkingStep[] {
  const deliveries = plural(input.deliveryCount)
  const suppliers = plural(input.supplierNames.length)
  return [
    {
      id: 'count',
      text: t(scorecardCountKey[deliveries][suppliers], {
        deliveries: qty(input.deliveryCount),
        suppliers: qty(input.supplierNames.length),
      }),
      delayMs: delay(scorecardCountDelayMs),
    },
    {
      id: 'rank',
      text: t('thinking.scorecard.rank', { names: formattersFor(currentLocale()).list(input.supplierNames) }),
      delayMs: delay(scorecardRankDelayMs),
    },
  ]
}

const reportDelayMs = 1200

export function comparisonSteps(input: { supplierCount: number }): ThinkingStep[] {
  return [{ id: 'compare', text: counted('thinking.compare.suppliers', input.supplierCount), delayMs: delay(reportDelayMs) }]
}

export function supplierRankingSteps(input: { supplierCount: number }): ThinkingStep[] {
  return [{ id: 'rank', text: counted('thinking.rank.suppliers', input.supplierCount), delayMs: delay(reportDelayMs) }]
}

const acrossKey = {
  onTime: {
    one: { one: 'thinking.onTime.across_one_one', other: 'thinking.onTime.across_one_other' },
    other: { one: 'thinking.onTime.across_other_one', other: 'thinking.onTime.across_other_other' },
  },
  leadTime: {
    one: { one: 'thinking.leadTime.across_one_one', other: 'thinking.leadTime.across_one_other' },
    other: { one: 'thinking.leadTime.across_other_one', other: 'thinking.leadTime.across_other_other' },
  },
} as const

function across(kind: 'onTime' | 'leadTime', eventCount: number, supplierCount: number): string {
  return t(acrossKey[kind][plural(eventCount)][plural(supplierCount)], {
    events: qty(eventCount),
    suppliers: qty(supplierCount),
  })
}

export function onTimeTrendSteps(input: { supplierCount: number; eventCount: number }): ThinkingStep[] {
  return [{ id: 'trend', text: across('onTime', input.eventCount, input.supplierCount), delayMs: delay(reportDelayMs) }]
}

export function leadTimeDistributionSteps(input: { supplierCount: number; eventCount: number }): ThinkingStep[] {
  return [{ id: 'distribution', text: across('leadTime', input.eventCount, input.supplierCount), delayMs: delay(reportDelayMs) }]
}

export function openPoAgingSteps(input: { poCount: number; lateCount: number }): ThinkingStep[] {
  return [
    {
      id: 'aging',
      text: tn('thinking.aging.orders', input.poCount, { orders: qty(input.poCount), late: qty(input.lateCount) }),
      delayMs: delay(reportDelayMs),
    },
  ]
}

export function spendSteps(input: { groupCount: number }): ThinkingStep[] {
  return [{ id: 'spend', text: counted('thinking.spend.groups', input.groupCount), delayMs: delay(reportDelayMs) }]
}

const listDelays = [600, 800, 1000] as const
const saveDelays = [800, 1100, 1400] as const

function paced(
  delays: readonly [number, number, number],
  first: { id: string; text: string },
  second: { id: string; text: string },
  third: { id: string; text: string },
): ThinkingStep[] {
  return [
    { id: first.id, text: first.text, delayMs: delay(delays[0]) },
    { id: second.id, text: second.text, delayMs: delay(delays[1]) },
    { id: third.id, text: third.text, delayMs: delay(delays[2]) },
  ]
}

function sharedText(values: readonly string[]): string | null {
  const first = values[0]
  if (first === undefined || first.length === 0) return null
  for (const value of values) {
    if (value !== first) return null
  }
  return first
}

export function purchaseOrderListSteps(
  orders: readonly { supplier_name: string; total_quantity_ordered: number; total_quantity_received: number }[],
): ThinkingStep[] {
  const name = sharedText(orders.map((order) => order.supplier_name))
  const order = orders[0] ?? null
  return paced(
    listDelays,
    { id: 'read', text: countedFor('thinking.read.purchaseOrder', orders.length, name) },
    {
      id: 'check',
      text:
        order === null
          ? counted('thinking.check.purchaseOrder', orders.length)
          : tn('thinking.purchaseOrder.ordered', order.total_quantity_ordered, {
              n: qty(order.total_quantity_ordered),
              name: order.supplier_name,
            }),
    },
    {
      id: 'review',
      text:
        order === null
          ? counted('thinking.review.purchaseOrder', orders.length)
          : tn('thinking.purchaseOrder.received', order.total_quantity_received, {
              n: qty(order.total_quantity_received),
              name: order.supplier_name,
            }),
    },
  )
}

export function supplierListSteps(rows: readonly { name: string; lead_time_days: number }[]): ThinkingStep[] {
  const name = sharedText(rows.map((row) => row.name))
  const row = rows[0] ?? null
  return paced(
    listDelays,
    { id: 'read', text: countedFor('thinking.read.supplier', rows.length, name) },
    {
      id: 'check',
      text:
        row === null
          ? counted('thinking.check.supplier', rows.length)
          : tn('thinking.leadTime.forName', row.lead_time_days, { n: qty(row.lead_time_days), name: row.name }),
    },
    { id: 'review', text: countedFor('thinking.review.supplier', rows.length, name) },
  )
}

export function productListSteps(rows: readonly { name: string; reorder_point: number }[]): ThinkingStep[] {
  const name = sharedText(rows.map((row) => row.name))
  const row = rows[0] ?? null
  return paced(
    listDelays,
    { id: 'read', text: countedFor('thinking.read.product', rows.length, name) },
    {
      id: 'check',
      text:
        row === null
          ? counted('thinking.check.product', rows.length)
          : t('thinking.product.reorderPoint', { n: qty(row.reorder_point), name: row.name }),
    },
    { id: 'review', text: countedFor('thinking.review.product', rows.length, name) },
  )
}

export function inventoryStockSteps(input: {
  rows: readonly { product_name: string; quantity_on_hand: number }[]
  warehouses: readonly { name: string }[]
}): ThinkingStep[] {
  const product = sharedText(input.rows.map((row) => row.product_name))
  const warehouse = sharedText(input.warehouses.map((row) => row.name))
  const row = input.rows[0] ?? null
  return paced(
    listDelays,
    { id: 'read', text: countedFor('thinking.read.stockRow', input.rows.length, product) },
    { id: 'check', text: countedFor('thinking.check.warehouse', input.warehouses.length, warehouse) },
    {
      id: 'review',
      text:
        row === null
          ? counted('thinking.review.stockRow', input.rows.length)
          : t('thinking.inventory.onHand', { n: qty(row.quantity_on_hand), name: row.product_name }),
    },
  )
}

export function inventoryMovementSteps(
  rows: readonly { product_name: string; quantity: number; balance_after: number }[],
): ThinkingStep[] {
  const name = sharedText(rows.map((row) => row.product_name))
  const row = rows[0] ?? null
  return paced(
    listDelays,
    { id: 'read', text: countedFor('thinking.read.inventoryTransaction', rows.length, name) },
    {
      id: 'check',
      text:
        row === null
          ? counted('thinking.check.inventoryTransaction', rows.length)
          : t('thinking.inventory.moved', { n: qty(row.quantity), name: row.product_name }),
    },
    {
      id: 'review',
      text:
        row === null
          ? counted('thinking.review.inventoryTransaction', rows.length)
          : t('thinking.inventory.balance', { n: qty(row.balance_after), name: row.product_name }),
    },
  )
}

export function shipmentListSteps(rows: readonly { supplier_name: string; shipping_method_name: string }[]): ThinkingStep[] {
  const name = sharedText(rows.map((row) => row.supplier_name))
  const row = rows[0] ?? null
  return paced(
    listDelays,
    { id: 'read', text: countedFor('thinking.read.shipment', rows.length, name) },
    {
      id: 'check',
      text:
        row === null
          ? counted('thinking.check.shipment', rows.length)
          : t('thinking.shipment.method', { method: row.shipping_method_name, name: row.supplier_name }),
    },
    { id: 'review', text: countedFor('thinking.review.shipment', rows.length, name) },
  )
}

export function nonconformanceListSteps(rows: readonly { supplier_name: string; quantity: number }[]): ThinkingStep[] {
  const name = sharedText(rows.map((row) => row.supplier_name))
  const row = rows[0] ?? null
  return paced(
    listDelays,
    { id: 'read', text: countedFor('thinking.read.nonconformance', rows.length, name) },
    {
      id: 'check',
      text:
        row === null
          ? counted('thinking.check.nonconformance', rows.length)
          : t('thinking.quality.rejected', { n: qty(row.quantity), name: row.supplier_name }),
    },
    { id: 'review', text: countedFor('thinking.review.nonconformance', rows.length, name) },
  )
}

export function shippingMethodListSteps(
  rows: readonly { name: string; transit_days_min: number; transit_days_max: number }[],
): ThinkingStep[] {
  const name = sharedText(rows.map((row) => row.name))
  const row = rows[0] ?? null
  return paced(
    listDelays,
    { id: 'read', text: countedFor('thinking.read.shippingMethod', rows.length, name) },
    {
      id: 'check',
      text:
        row === null
          ? counted('thinking.check.shippingMethod', rows.length)
          : t('thinking.shipping.transit', {
              min: qty(row.transit_days_min),
              max: qty(row.transit_days_max),
              name: row.name,
            }),
    },
    { id: 'review', text: countedFor('thinking.review.shippingMethod', rows.length, name) },
  )
}

export function approvedSupplierListSteps(
  rows: readonly { supplier_name: string; product_name: string; lead_time_days: number; min_order_qty: number }[],
): ThinkingStep[] {
  const name = sharedText(rows.map((row) => row.supplier_name))
  const row = rows[0] ?? null
  return paced(
    listDelays,
    { id: 'read', text: countedFor('thinking.read.approvedSupplier', rows.length, name) },
    {
      id: 'check',
      text:
        row === null
          ? counted('thinking.check.approvedSupplier', rows.length)
          : tn('thinking.leadTime.forName', row.lead_time_days, { n: qty(row.lead_time_days), name: row.supplier_name }),
    },
    {
      id: 'review',
      text:
        row === null
          ? counted('thinking.review.approvedSupplier', rows.length)
          : t('thinking.approved.minimum', { n: qty(row.min_order_qty), name: row.product_name }),
    },
  )
}

export function privateNoteListSteps(rows: readonly unknown[]): ThinkingStep[] {
  return paced(
    listDelays,
    { id: 'read', text: counted('thinking.read.privateNote', rows.length) },
    { id: 'check', text: counted('thinking.check.privateNote', rows.length) },
    { id: 'review', text: counted('thinking.review.privateNote', rows.length) },
  )
}

export function certificateListSteps(rows: readonly { supplier_name: string; status: string }[]): ThinkingStep[] {
  const name = sharedText(rows.map((row) => row.supplier_name))
  const row = rows[0] ?? null
  return paced(
    listDelays,
    { id: 'read', text: countedFor('thinking.read.certificate', rows.length, name) },
    {
      id: 'check',
      text:
        row === null
          ? counted('thinking.check.certificate', rows.length)
          : t('thinking.certificate.status', { status: labelled(certificateStatusKey, row.status), name: row.supplier_name }),
    },
    { id: 'review', text: countedFor('thinking.review.certificate', rows.length, name) },
  )
}

const newPoKey = {
  plain: {
    one: { one: 'thinking.newPo.plain_one_one', other: 'thinking.newPo.plain_one_other' },
    other: { one: 'thinking.newPo.plain_other_one', other: 'thinking.newPo.plain_other_other' },
  },
  product: {
    one: { one: 'thinking.newPo.product_one_one', other: 'thinking.newPo.product_one_other' },
    other: { one: 'thinking.newPo.product_other_one', other: 'thinking.newPo.product_other_other' },
  },
  warehouse: {
    one: { one: 'thinking.newPo.warehouse_one_one', other: 'thinking.newPo.warehouse_one_other' },
    other: { one: 'thinking.newPo.warehouse_other_one', other: 'thinking.newPo.warehouse_other_other' },
  },
  both: {
    one: { one: 'thinking.newPo.both_one_one', other: 'thinking.newPo.both_one_other' },
    other: { one: 'thinking.newPo.both_other_one', other: 'thinking.newPo.both_other_other' },
  },
} as const

export function newPurchaseOrderSteps(input: {
  suppliers: readonly { name: string }[]
  products: readonly { name: string }[]
  warehouses: readonly { name: string }[]
  shippingMethods: readonly { name: string }[]
}): ThinkingStep[] {
  const supplier = sharedText(input.suppliers.map((row) => row.name))
  const product = sharedText(input.products.map((row) => row.name))
  const warehouse = sharedText(input.warehouses.map((row) => row.name))
  const method = sharedText(input.shippingMethods.map((row) => row.name))
  const shape = product === null ? (warehouse === null ? 'plain' : 'warehouse') : warehouse === null ? 'product' : 'both'
  return paced(
    listDelays,
    { id: 'read', text: countedFor('thinking.read.supplier', input.suppliers.length, supplier) },
    {
      id: 'check',
      text: t(newPoKey[shape][plural(input.products.length)][plural(input.warehouses.length)], {
        products: qty(input.products.length),
        warehouses: qty(input.warehouses.length),
        product: product ?? '',
        warehouse: warehouse ?? '',
      }),
    },
    { id: 'load', text: countedFor('thinking.load.shippingMethod', input.shippingMethods.length, method) },
  )
}

const dashboardReviewKey = {
  one: {
    one: 'thinking.dashboard.review_one_one',
    other: 'thinking.dashboard.review_one_other',
  },
  other: {
    one: 'thinking.dashboard.review_other_one',
    other: 'thinking.dashboard.review_other_other',
  },
} as const

export function dashboardSteps(input: {
  orders: readonly { supplier_name: string }[]
  belowReorder: readonly unknown[]
  receipts: readonly unknown[]
  movements: readonly unknown[]
}): ThinkingStep[] {
  const name = sharedText(input.orders.map((order) => order.supplier_name))
  return paced(
    listDelays,
    { id: 'read', text: countedFor('thinking.read.purchaseOrder', input.orders.length, name) },
    { id: 'check', text: counted('thinking.check.reorderAlert', input.belowReorder.length) },
    {
      id: 'review',
      text: t(dashboardReviewKey[plural(input.receipts.length)][plural(input.movements.length)], {
        receipts: qty(input.receipts.length),
        movements: qty(input.movements.length),
      }),
    },
  )
}

export function shippingMethodSaveSteps(input: {
  name: string
  mode: string
  transitDaysMin: number
  transitDaysMax: number
}): ThinkingStep[] {
  return paced(
    saveDelays,
    { id: 'save', text: t('thinking.save.name', { name: input.name }) },
    {
      id: 'check',
      text: t('thinking.shipping.modeTransit', {
        mode: labelled(shippingModeKey, input.mode),
        min: qty(input.transitDaysMin),
        max: qty(input.transitDaysMax),
      }),
    },
    { id: 'confirm', text: t('thinking.save.confirm', { name: input.name }) },
  )
}

export function leadTimeListSteps(
  rows: readonly { supplier_name: string; product_name: string; lead_time_days: number }[],
): ThinkingStep[] {
  const name = sharedText(rows.map((row) => row.supplier_name))
  const row = rows[0] ?? null
  return paced(
    listDelays,
    { id: 'read', text: countedFor('thinking.read.leadTime', rows.length, name) },
    {
      id: 'check',
      text:
        row === null
          ? counted('thinking.check.leadTime', rows.length)
          : tn('thinking.leadTime.forName', row.lead_time_days, { n: qty(row.lead_time_days), name: row.product_name }),
    },
    { id: 'review', text: countedFor('thinking.review.leadTime', rows.length, name) },
  )
}

export function leadTimeSaveSteps(input: { supplierName: string; productName: string; leadTimeDays: number }): ThinkingStep[] {
  return paced(
    saveDelays,
    { id: 'save', text: t('thinking.save.name', { name: input.supplierName }) },
    {
      id: 'check',
      text: tn('thinking.leadTime.forName', input.leadTimeDays, { n: qty(input.leadTimeDays), name: input.productName }),
    },
    { id: 'confirm', text: t('thinking.save.confirm', { name: input.supplierName }) },
  )
}

export function approvedSupplierSaveSteps(input: {
  productName: string
  supplierName: string
  unitPrice: string
  leadTimeDays: number
  minOrderQty: number
}): ThinkingStep[] {
  return paced(
    saveDelays,
    { id: 'save', text: t('thinking.approved.save', { product: input.productName, supplier: input.supplierName }) },
    {
      id: 'check',
      text: tn('thinking.approved.price', input.leadTimeDays, {
        price: money(input.unitPrice),
        n: qty(input.leadTimeDays),
      }),
    },
    { id: 'confirm', text: t('thinking.approved.confirmMinimum', { n: qty(input.minOrderQty) }) },
  )
}

export function receivingSettingsListSteps(input: {
  suppliers: readonly { supplier_name: string }[]
  samplePercent: number
  newSupplierDays: number
}): ThinkingStep[] {
  const name = sharedText(input.suppliers.map((row) => row.supplier_name))
  return paced(
    listDelays,
    { id: 'read', text: countedFor('thinking.read.supplier', input.suppliers.length, name) },
    {
      id: 'check',
      text: t('thinking.receiving.window', {
        percent: qty(input.samplePercent),
        days: qty(input.newSupplierDays),
      }),
    },
    { id: 'review', text: countedFor('thinking.review.supplier', input.suppliers.length, name) },
  )
}

export function receivingSettingsSaveSteps(input: {
  name: string
  samplePercent: number
  newSupplierDays: number
}): ThinkingStep[] {
  return paced(
    saveDelays,
    { id: 'save', text: t('thinking.save.name', { name: input.name }) },
    {
      id: 'check',
      text: t('thinking.receiving.window', {
        percent: qty(input.samplePercent),
        days: qty(input.newSupplierDays),
      }),
    },
    { id: 'confirm', text: t('thinking.save.confirm', { name: input.name }) },
  )
}

export function receiptCorrectionSteps(input: { quantity: number }): ThinkingStep[] {
  return [
    {
      id: 'correct',
      text: t('thinking.receiving.correct', { n: qty(input.quantity) }),
      delayMs: delay(receiveDelayMs),
    },
  ]
}
