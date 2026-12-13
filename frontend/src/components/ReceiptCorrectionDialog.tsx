import { useState } from 'react'
import {
  client,
  type CorrectionKind,
  type ErrorResponse,
  type GoodsReceipt,
  type GoodsReceiptCorrectionCreate,
} from '../api/client.ts'
import { settle } from './errors.ts'
import { ChoiceField, IntegerField, TextField } from './fields.tsx'
import { FormDialog } from './FormDialog.tsx'
import { blankToNull } from './format.ts'
import { useI18n } from '../i18n/I18nProvider.tsx'
import { receiptCorrectionSteps, ThinkingSteps, useThinking } from '../thinking/index.ts'

export function ReceiptCorrectionDialog({
  receipt,
  onOpenChange,
  onSaved,
}: {
  receipt: GoodsReceipt
  onOpenChange: (open: boolean) => void
  onSaved: (receipt: GoodsReceipt) => void
}) {
  const { t, fmt } = useI18n()
  const thinking = useThinking()
  const lines = receipt.lines.filter((line) => line.quantity - line.quantity_rejected > 0)
  const [kinds, setKinds] = useState<Record<number, CorrectionKind>>(() => {
    const initial: Record<number, CorrectionKind> = {}
    for (const line of lines) initial[line.id] = 'rejection'
    return initial
  })
  const [quantities, setQuantities] = useState<Record<number, number | null>>(() => {
    const initial: Record<number, number | null> = {}
    for (const line of lines) initial[line.id] = null
    return initial
  })
  const [reasons, setReasons] = useState<Record<number, string>>({})
  const [error, setError] = useState<ErrorResponse | null>(null)
  const [saving, setSaving] = useState(false)

  async function submit() {
    const payload: GoodsReceiptCorrectionCreate['lines'] = []
    for (const line of lines) {
      const accepted = line.quantity - line.quantity_rejected
      const quantity = quantities[line.id]
      if (quantity === null || quantity === undefined) continue
      if (!Number.isInteger(quantity) || quantity < 1 || quantity > accepted) {
        setError({
          code: 'validation',
          message: t('receive.correction.quantityRange', { max: fmt.quantity(accepted), sku: line.product_sku }),
        })
        return
      }
      const reason = blankToNull(reasons[line.id] ?? '')
      payload.push({
        goods_receipt_line_id: line.id,
        kind: kinds[line.id] ?? 'rejection',
        quantity,
        ...(reason === null ? {} : { reason }),
      })
    }
    if (payload.length === 0) {
      setError({ code: 'validation', message: t('receive.correction.required') })
      return
    }
    const quantity = payload.reduce((total, line) => total + line.quantity, 0)
    setSaving(true)
    const result = await thinking.run(receiptCorrectionSteps({ quantity }), () =>
      settle<GoodsReceipt>(
        client.POST('/api/goods-receipts/{goods_receipt_id}/corrections', {
          params: { path: { goods_receipt_id: receipt.id } },
          body: { lines: payload },
        }),
      ),
    )
    setSaving(false)
    if ('error' in result) {
      setError(result.error)
      return
    }
    onSaved(result.data)
  }

  return (
    <FormDialog
      open
      title={t('receive.correction.title')}
      description={t('receive.correction.description')}
      error={error}
      saving={saving}
      submitLabel={saving ? t('receive.correction.submitting') : t('receive.correction.submit')}
      onOpenChange={onOpenChange}
      onSubmit={() => void submit()}
    >
      {lines.map((line) => {
        const accepted = line.quantity - line.quantity_rejected
        return (
          <div className="page-stack" key={line.id}>
            <ChoiceField
              label={t('receive.correction.kind', { sku: line.product_sku })}
              value={kinds[line.id] ?? 'rejection'}
              onValueChange={(next) => {
                if (next !== 'rejection' && next !== 'shortage') return
                setKinds((current) => ({ ...current, [line.id]: next }))
              }}
              options={[
                { value: 'rejection', label: t('receive.correction.rejection') },
                { value: 'shortage', label: t('receive.correction.shortage') },
              ]}
            />
            <IntegerField
              label={t('receive.correction.quantityFor', { sku: line.product_sku })}
              value={quantities[line.id] ?? null}
              min={1}
              max={accepted}
              onValueChange={(quantity) => setQuantities((current) => ({ ...current, [line.id]: quantity }))}
            />
            <TextField
              label={t('receive.correction.reasonFor', { sku: line.product_sku })}
              value={reasons[line.id] ?? ''}
              onValueChange={(reason) => setReasons((current) => ({ ...current, [line.id]: reason }))}
            />
          </div>
        )
      })}
      {thinking.steps.length > 0 ? <ThinkingSteps steps={thinking.steps} /> : null}
    </FormDialog>
  )
}
