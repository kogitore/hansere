import type {
  CertificateStatus,
  ChangeRequestStatus,
  MovementType,
  NonconformanceStatus,
  PurchaseOrderStatus,
  ShipmentStatus,
} from '../api/client.ts'
import type { MessageKey } from '../i18n/catalog.ts'
import { useI18n } from '../i18n/I18nProvider.tsx'
import { textOrDash } from './format.ts'

const statusKey: Record<PurchaseOrderStatus, MessageKey> = {
  draft: 'enums.purchaseOrderStatus.draft',
  submitted: 'enums.purchaseOrderStatus.submitted',
  partially_received: 'enums.purchaseOrderStatus.partially_received',
  received: 'enums.purchaseOrderStatus.received',
  cancelled: 'enums.purchaseOrderStatus.cancelled',
}

const movementKey: Record<MovementType, MessageKey> = {
  opening: 'enums.movementType.opening',
  receipt: 'enums.movementType.receipt',
  adjustment: 'enums.movementType.adjustment',
  receipt_correction: 'enums.movementType.receipt_correction',
}

const shipmentKey: Record<ShipmentStatus, MessageKey> = {
  in_transit: 'enums.shipmentStatus.in_transit',
  received: 'enums.shipmentStatus.received',
  cancelled: 'enums.shipmentStatus.cancelled',
}

const changeRequestKey: Record<ChangeRequestStatus, MessageKey> = {
  pending: 'enums.changeRequestStatus.pending',
  accepted: 'enums.changeRequestStatus.accepted',
  rejected: 'enums.changeRequestStatus.rejected',
  withdrawn: 'enums.changeRequestStatus.withdrawn',
}

const nonconformanceKey: Record<NonconformanceStatus, MessageKey> = {
  open: 'enums.nonconformanceStatus.open',
  responded: 'enums.nonconformanceStatus.responded',
  closed: 'enums.nonconformanceStatus.closed',
}

const certificateKey: Record<CertificateStatus, MessageKey> = {
  valid: 'enums.certificateStatus.valid',
  expiring: 'enums.certificateStatus.expiring',
  expired: 'enums.certificateStatus.expired',
}

function EnumBadge({ value, keys }: { value: string | null | undefined; keys: Record<string, MessageKey> }) {
  const { t } = useI18n()
  if (value === null || value === undefined || !Object.hasOwn(keys, value)) {
    return <span className="badge">{textOrDash(value)}</span>
  }
  return <span className={`badge badge-${value}`}>{t(keys[value])}</span>
}

export function ShipmentStatusBadge({ status }: { status: ShipmentStatus }) {
  return <EnumBadge value={status} keys={shipmentKey} />
}

export function ChangeRequestStatusBadge({ status }: { status: ChangeRequestStatus }) {
  return <EnumBadge value={status} keys={changeRequestKey} />
}

export function NonconformanceStatusBadge({ status }: { status: NonconformanceStatus }) {
  return <EnumBadge value={status} keys={nonconformanceKey} />
}

export function CertificateStatusBadge({ status }: { status: CertificateStatus }) {
  return <EnumBadge value={status} keys={certificateKey} />
}

export function StatusBadge({ status }: { status: PurchaseOrderStatus }) {
  const { t } = useI18n()
  return <span className={`badge badge-${status}`}>{t(statusKey[status])}</span>
}

export function MovementBadge({ type }: { type: MovementType }) {
  const { t } = useI18n()
  return <span className={`badge badge-${type}`}>{t(movementKey[type])}</span>
}

export function ActiveBadge({ active }: { active: boolean }) {
  const { t } = useI18n()
  return (
    <span className={active ? 'badge badge-active' : 'badge badge-inactive'}>
      {active ? t('common.active') : t('common.inactive')}
    </span>
  )
}

export function BelowReorderBadge({ below }: { below: boolean }) {
  const { t } = useI18n()
  if (!below) return <span className="badge badge-ok">{t('common.ok')}</span>
  return <span className="badge badge-below">{t('common.belowReorder')}</span>
}
