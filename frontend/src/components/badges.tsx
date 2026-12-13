import type { MovementType, PurchaseOrderStatus } from '../api/client.ts'
import type { MessageKey } from '../i18n/catalog.ts'
import { useI18n } from '../i18n/I18nProvider.tsx'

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
