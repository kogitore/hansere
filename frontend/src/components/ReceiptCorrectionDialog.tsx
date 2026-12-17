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
import { RejectionCodeFields, focusRejectionField, useRejectionReasons } from './rejectionCodes.tsx'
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
  const [reasonIds, setReasonIds] = useState<Record<number, number | null>>({})
  const [notesByLine, setNotesByLine] = useState<Record<number, string>>({})
  const [shortageReasons, setShortageReasons] = useState<Record<number, string>>({})
  const [fieldErrors, setFieldErrors] = useState<Record<number, { code: string | null; note: string | null }>>({})
  const [error, setError] = useState<ErrorResponse | null>(null)
  const [saving, setSaving] = useState(false)
  const codes = useRejectionReasons()

  async function submit() {
    const payload: GoodsReceiptCorrectionCreate['lines'] = []
    const nextErrors: Record<number, { code: string | null; note: string | null }> = {}
    let focus: { lineId: number; field: 'code' | 'note' } | null = null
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
      const kind = kinds[line.id] ?? 'rejection'
      const entry: GoodsReceiptCorrectionCreate['lines'][number] = {
        goods_receipt_line_id: line.id,
        kind,
        quantity,
      }
      if (kind === 'shortage') {
        const reason = blankToNull(shortageReasons[line.id] ?? '')
        if (reason !== null) entry.reason = reason
      } else {
        if (codes.status !== 'ready' || codes.items.length === 0) {
          setFieldErrors({})
          return
        }
        const selected = codes.items.find((item) => item.id === (reasonIds[line.id] ?? null)) ?? null
        const note = (notesByLine[line.id] ?? '').trim()
        const codeMessage = selected === null ? t('receive.dialog.chooseCode') : null
        const noteMessage = selected?.requires_note && note.length === 0 ? t('receive.dialog.noteRequired') : null
        if (codeMessage !== null || noteMessage !== null) {
          nextErrors[line.id] = { code: codeMessage, note: noteMessage }
          focus ??= { lineId: line.id, field: codeMessage !== null ? 'code' : 'note' }
          continue
        }
        if (selected !== null) {
          entry.rejection_reason_id = selected.id
          const reason = blankToNull(note)
          if (reason !== null) entry.reason = reason
        }
      }
      payload.push(entry)
    }
    if (focus !== null) {
      setFieldErrors(nextErrors)
      setError(null)
      focusRejectionField(focus.lineId, focus.field)
      return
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
      error={error ?? (codes.status === 'error' ? codes.error : null)}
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
            {(kinds[line.id] ?? 'rejection') === 'shortage' ? (
              <TextField
                label={t('receive.correction.reasonFor', { sku: line.product_sku })}
                value={shortageReasons[line.id] ?? ''}
                onValueChange={(reason) => setShortageReasons((current) => ({ ...current, [line.id]: reason }))}
              />
            ) : (
              <RejectionCodeFields
                sku={line.product_sku}
                lineId={line.id}
                codes={codes}
                reasonId={reasonIds[line.id] ?? null}
                note={notesByLine[line.id] ?? ''}
                codeError={fieldErrors[line.id]?.code ?? null}
                noteError={fieldErrors[line.id]?.note ?? null}
                onReasonId={(reasonId) => {
                  setReasonIds((current) => ({ ...current, [line.id]: reasonId }))
                  setFieldErrors((current) => ({ ...current, [line.id]: { code: null, note: current[line.id]?.note ?? null } }))
                }}
                onNote={(note) => {
                  setNotesByLine((current) => ({ ...current, [line.id]: note }))
                  setFieldErrors((current) => ({ ...current, [line.id]: { code: current[line.id]?.code ?? null, note: null } }))
                }}
              />
            )}
          </div>
        )
      })}
      {thinking.steps.length > 0 ? <ThinkingSteps steps={thinking.steps} /> : null}
    </FormDialog>
  )
}
