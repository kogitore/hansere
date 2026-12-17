import { Combobox, ComboboxContent, ComboboxEmpty, ComboboxInput, ComboboxList } from '@ui-sdk/react/combobox'
import { Field, FieldLabel } from '@ui-sdk/react/field'
import { Input } from '@ui-sdk/react/input'
import { useEffect, useState } from 'react'
import { client, type ErrorResponse, type RejectionReason } from '../api/client.ts'
import { useI18n } from '../i18n/I18nProvider.tsx'
import { isErrorResponse } from './errors.ts'

export type RejectionCodeState =
  | { status: 'loading'; items: RejectionReason[]; error: null }
  | { status: 'error'; items: RejectionReason[]; error: ErrorResponse }
  | { status: 'ready'; items: RejectionReason[]; error: null }

export function useRejectionReasons(includeInactive = false) {
  const [tick, setTick] = useState(0)
  const [state, setState] = useState<RejectionCodeState>({ status: 'loading', items: [], error: null })

  useEffect(() => {
    const controller = new AbortController()
    setState({ status: 'loading', items: [], error: null })
    void client
      .GET('/api/rejection-reasons', {
        params: includeInactive ? { query: { include_inactive: true } } : {},
        signal: controller.signal,
      })
      .then((result) => {
        if (controller.signal.aborted) return
        if (!result.response.ok || result.data === undefined) {
          const error = isErrorResponse(result.error)
            ? result.error
            : { code: 'http', message: result.response.statusText }
          setState({ status: 'error', items: [], error })
          return
        }
        setState({ status: 'ready', items: result.data, error: null })
      })
      .catch(() => {
        if (controller.signal.aborted) return
        setState({ status: 'error', items: [], error: { code: 'http', message: 'Request failed' } })
      })
    return () => controller.abort()
  }, [includeInactive, tick])

  return { ...state, reload: () => setTick((value) => value + 1) }
}

function codeScore(item: { label: string; keywords?: readonly string[] }, query: string): number | boolean {
  const text = query.trim().toLowerCase()
  if (text.length === 0) return true
  const code = (item.keywords?.[0] ?? '').toLowerCase()
  const name = (item.keywords?.[1] ?? '').toLowerCase()
  if (code === text) return 3
  if (code.startsWith(text)) return 2
  if (name.includes(text)) return 1
  return false
}

export function RejectionCodeFields({
  sku,
  lineId,
  codes,
  reasonId,
  note,
  codeError,
  noteError,
  onReasonId,
  onNote,
}: {
  sku: string
  lineId: number
  codes: RejectionCodeState
  reasonId: number | null
  note: string
  codeError: string | null
  noteError: string | null
  onReasonId: (reasonId: number | null) => void
  onNote: (note: string) => void
}) {
  const { t } = useI18n()
  const selected = codes.items.find((item) => item.id === reasonId) ?? null
  const items = codes.items.map((item) => ({
    value: String(item.id),
    label: t('common.codeName', { code: item.code, name: item.name }),
    keywords: [item.code, item.name],
  }))
  const noteLabel = selected?.requires_note
    ? t('receive.dialog.noteFor', { sku })
    : `${t('receive.dialog.noteFor', { sku })} ${t('receive.dialog.optional')}`
  return (
    <>
      <Field>
        <FieldLabel>{t('receive.dialog.codeFor', { sku })}</FieldLabel>
        <Combobox
          items={items}
          value={reasonId === null ? null : String(reasonId)}
          onValueChange={(next) => onReasonId(next === null ? null : Number(next))}
          disabled={codes.status !== 'ready'}
          autoHighlight
          filter={codeScore}
        >
          <ComboboxInput
            id={`rejection-code-${lineId}`}
            placeholder={codes.status === 'loading' ? t('receive.dialog.codesLoading') : undefined}
            aria-invalid={codeError !== null || undefined}
          />
          <ComboboxContent>
            <ComboboxEmpty>{t('common.none')}</ComboboxEmpty>
            <ComboboxList />
          </ComboboxContent>
        </Combobox>
        {codeError === null ? null : <p>{codeError}</p>}
      </Field>
      {codes.status === 'ready' && codes.items.length === 0 ? <p>{t('receive.dialog.codesEmpty')}</p> : null}
      <Field>
        <FieldLabel>{noteLabel}</FieldLabel>
        <Input
          id={`rejection-note-${lineId}`}
          value={note}
          onValueChange={onNote}
          aria-invalid={noteError !== null || undefined}
        />
        {noteError === null ? null : <p>{noteError}</p>}
      </Field>
    </>
  )
}

export function focusRejectionField(lineId: number, field: 'code' | 'note') {
  const node = document.getElementById(field === 'code' ? `rejection-code-${lineId}` : `rejection-note-${lineId}`)
  if (node instanceof HTMLElement) node.focus()
}

export function RejectionReasonText({
  rejectionReason,
  reason,
}: {
  rejectionReason: { code: string; name: string } | null
  reason: string | null
}) {
  const { t } = useI18n()
  if (rejectionReason === null) return <>{reason}</>
  return (
    <>
      <span>{t('common.codeName', { code: rejectionReason.code, name: rejectionReason.name })}</span>
      {reason === null || reason.length === 0 ? null : (
        <>
          <br />
          <span>{reason}</span>
        </>
      )}
    </>
  )
}
