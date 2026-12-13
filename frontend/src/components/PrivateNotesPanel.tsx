import { Button } from '@ui-sdk/react/button'
import { Field, FieldLabel } from '@ui-sdk/react/field'
import { Textarea } from '@ui-sdk/react/textarea'
import { useState } from 'react'
import { client, type ErrorResponse, type PrivateNote } from '../api/client.ts'
import { useCurrentUser } from '../app/AuthProvider.tsx'
import { useI18n } from '../i18n/I18nProvider.tsx'
import { ThinkingGate, privateNoteListSteps } from '../thinking/index.ts'
import { useApi } from './apiQuery.ts'
import { EmptyState } from './EmptyState.tsx'
import { ErrorAlert } from './ErrorAlert.tsx'
import { settle } from './errors.ts'
import { formatDateTime } from './format.ts'

const bodyLimit = 4000

export type PrivateNotesSubject = { kind: 'supplier'; id: number } | { kind: 'purchaseOrder'; id: number }

export function PrivateNotesPanel({ subject }: { subject: PrivateNotesSubject }) {
  const { t } = useI18n()
  const guest = useCurrentUser().is_guest
  const [body, setBody] = useState('')
  const [error, setError] = useState<ErrorResponse | null>(null)
  const [saving, setSaving] = useState(false)
  const notes = useApi((signal) => {
    if (subject.kind === 'supplier') {
      return client.GET('/api/suppliers/{supplier_id}/private-notes', {
        params: { path: { supplier_id: subject.id } },
        signal,
      })
    }
    return client.GET('/api/purchase-orders/{purchase_order_id}/private-notes', {
      params: { path: { purchase_order_id: subject.id } },
      signal,
    })
  }, [subject.kind, subject.id])

  async function addNote() {
    const text = body.trim()
    if (text.length === 0 || guest) return
    setSaving(true)
    setError(null)
    const result =
      subject.kind === 'supplier'
        ? await settle<PrivateNote>(
            client.POST('/api/suppliers/{supplier_id}/private-notes', {
              params: { path: { supplier_id: subject.id } },
              body: { body: text },
            }),
          )
        : await settle<PrivateNote>(
            client.POST('/api/purchase-orders/{purchase_order_id}/private-notes', {
              params: { path: { purchase_order_id: subject.id } },
              body: { body: text },
            }),
          )
    setSaving(false)
    if ('error' in result) {
      setError(result.error)
      return
    }
    setBody('')
    notes.reload()
  }

  const locked = guest || saving || body.trim().length === 0

  return (
    <section className="section-block" aria-label={t('notes.title')}>
      <h2>{t('notes.title')}</h2>
      <p>{t('notes.hint')}</p>
      <ThinkingGate
        query={notes}
        loading={t('notes.loading')}
        plan={notes.status === 'ready' && notes.data !== null ? privateNoteListSteps(notes.data) : null}
      >
        {(rows) =>
          rows.length === 0 ? (
            <EmptyState title={t('notes.empty')} />
          ) : (
            <ul>
              {rows.map((note) => (
                <li key={note.id}>
                  <p>{note.body}</p>
                  <p>{note.author_display_name}</p>
                  <p>{formatDateTime(note.created_at)}</p>
                </li>
              ))}
            </ul>
          )
        }
      </ThinkingGate>
      {guest ? <p>{t('notes.guest')}</p> : null}
      <ErrorAlert error={error} />
      <Field>
        <FieldLabel>{t('notes.bodyLabel')}</FieldLabel>
        <Textarea value={body} onValueChange={setBody} maxLength={bodyLimit} disabled={guest || saving} />
      </Field>
      <p>{t('notes.counter', { n: String(body.length) })}</p>
      <Button
        data-variant="solid"
        disabled={locked}
        onClick={() => {
          void addNote()
        }}
      >
        {t('notes.add')}
      </Button>
    </section>
  )
}
