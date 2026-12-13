import type { InspectionMode, ReceivingMode, ResolvedReceivingMode } from '../api/client.ts'
import type { MessageKey } from '../i18n/catalog.ts'

export const inspectionModeKey: Record<InspectionMode, MessageKey> = {
  full: 'enums.inspectionMode.full',
  sampling: 'enums.inspectionMode.sampling',
  skip: 'enums.inspectionMode.skip',
}

export const receivingModeKey: Record<ReceivingMode, MessageKey> = {
  full: 'enums.receivingMode.full',
  sampling: 'enums.receivingMode.sampling',
  skip: 'enums.receivingMode.skip',
  auto: 'enums.receivingMode.auto',
}

const rank: Record<InspectionMode, number> = { full: 3, sampling: 2, skip: 1 }

export function inspectionModesAtLeast(mode: InspectionMode): InspectionMode[] {
  const floor = rank[mode]
  return (['full', 'sampling', 'skip'] as const).filter((item) => rank[item] >= floor)
}

export function suggestedSampleSize(quantity: number, samplePercent: number): number {
  if (quantity < 1) return 1
  const raw = Math.ceil((quantity * samplePercent) / 100)
  const sized = raw < 1 ? 1 : raw
  return sized > quantity ? quantity : sized
}

type Translate = (key: MessageKey, params?: Record<string, string | number>) => string

function reasonText(translate: Translate, resolved: ResolvedReceivingMode): string {
  if (resolved.reason === 'new_supplier') return translate('receive.mode.reason.newSupplier')
  if (resolved.reason === 'insufficient_data') return translate('receive.mode.reason.insufficient')
  const score = resolved.stability_score ?? ''
  if (resolved.reason === 'score_at_or_above') {
    return translate('receive.mode.reason.atOrAbove', { score, threshold: resolved.threshold })
  }
  if (resolved.reason === 'score_below') {
    return translate('receive.mode.reason.below', { score, threshold: resolved.threshold })
  }
  return translate(resolved.source === 'supplier' ? 'receive.mode.source.supplier' : 'receive.mode.source.company')
}

export function receivingStatus(translate: Translate, resolved: ResolvedReceivingMode): string {
  const mode = translate(inspectionModeKey[resolved.mode])
  if (resolved.configured_mode === 'auto' && resolved.reason !== null) {
    return translate('receive.mode.statusAuto', { mode, reason: reasonText(translate, resolved) })
  }
  const detail =
    resolved.reason === null
      ? translate(resolved.source === 'supplier' ? 'receive.mode.source.supplier' : 'receive.mode.source.company')
      : reasonText(translate, resolved)
  return translate('receive.mode.status', { mode, detail })
}
