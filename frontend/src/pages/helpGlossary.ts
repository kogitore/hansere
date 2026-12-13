import type { MessageKey } from '../i18n/catalog.ts'

export type HelpTermStatus = 'live' | 'pending'

type HelpPartId = 'definition' | 'setBy' | 'changes' | 'differs' | 'example'

type HelpPart = {
  id: HelpPartId
  label: MessageKey
}

type HelpTerm = {
  id: string
  status: HelpTermStatus
  name: MessageKey
  definition: MessageKey
  setBy: MessageKey
  changes: MessageKey
  differs: MessageKey
  example: MessageKey
  fields: readonly string[]
}

export const helpParts = [
  { id: 'definition', label: 'help.part.definition' },
  { id: 'setBy', label: 'help.part.setBy' },
  { id: 'changes', label: 'help.part.changes' },
  { id: 'differs', label: 'help.part.differs' },
  { id: 'example', label: 'help.part.example' },
] as const satisfies readonly HelpPart[]

export const helpTerms = [
  {
    id: 'needDate',
    status: 'live',
    name: 'help.term.needDate.name',
    definition: 'help.term.needDate.definition',
    setBy: 'help.term.needDate.setBy',
    changes: 'help.term.needDate.changes',
    differs: 'help.term.needDate.differs',
    example: 'help.term.needDate.example',
    fields: ['purchase_orders.need_by_date'],
  },
  {
    id: 'suggestedShipDate',
    status: 'pending',
    name: 'help.term.suggestedShipDate.name',
    definition: 'help.term.suggestedShipDate.definition',
    setBy: 'help.term.suggestedShipDate.setBy',
    changes: 'help.term.suggestedShipDate.changes',
    differs: 'help.term.suggestedShipDate.differs',
    example: 'help.term.suggestedShipDate.example',
    fields: ['suggested_ship_date'],
  },
  {
    id: 'shipDate',
    status: 'live',
    name: 'help.term.shipDate.name',
    definition: 'help.term.shipDate.definition',
    setBy: 'help.term.shipDate.setBy',
    changes: 'help.term.shipDate.changes',
    differs: 'help.term.shipDate.differs',
    example: 'help.term.shipDate.example',
    fields: ['shipments.shipped_date', 'shipments.tracking_ref'],
  },
  {
    id: 'deliveryDate',
    status: 'live',
    name: 'help.term.deliveryDate.name',
    definition: 'help.term.deliveryDate.definition',
    setBy: 'help.term.deliveryDate.setBy',
    changes: 'help.term.deliveryDate.changes',
    differs: 'help.term.deliveryDate.differs',
    example: 'help.term.deliveryDate.example',
    fields: [
      'purchase_order_lines.eta_source',
      'purchase_orders.eta_earliest_date',
      'purchase_orders.eta_latest_date',
      'purchase_order_lines.promised_date',
      'shipments.eta_earliest_date',
      'shipments.eta_latest_date',
      'goods_receipts.delivered_date',
    ],
  },
  {
    id: 'receiptDate',
    status: 'live',
    name: 'help.term.receiptDate.name',
    definition: 'help.term.receiptDate.definition',
    setBy: 'help.term.receiptDate.setBy',
    changes: 'help.term.receiptDate.changes',
    differs: 'help.term.receiptDate.differs',
    example: 'help.term.receiptDate.example',
    fields: ['goods_receipts.received_at'],
  },
  {
    id: 'leadTime',
    status: 'live',
    name: 'help.term.leadTime.name',
    definition: 'help.term.leadTime.definition',
    setBy: 'help.term.leadTime.setBy',
    changes: 'help.term.leadTime.changes',
    differs: 'help.term.leadTime.differs',
    example: 'help.term.leadTime.example',
    fields: [
      'lead_times.lead_time_days',
      'suppliers.lead_time_days',
      'shipping_methods.transit_days_min',
      'shipping_methods.transit_days_max',
    ],
  },
  {
    id: 'partialReceipt',
    status: 'live',
    name: 'help.term.partialReceipt.name',
    definition: 'help.term.partialReceipt.definition',
    setBy: 'help.term.partialReceipt.setBy',
    changes: 'help.term.partialReceipt.changes',
    differs: 'help.term.partialReceipt.differs',
    example: 'help.term.partialReceipt.example',
    fields: [
      'purchase_orders.status',
      'purchase_order_lines.quantity_received',
      'goods_receipt_lines.quantity_rejected',
    ],
  },
] as const satisfies readonly HelpTerm[]
