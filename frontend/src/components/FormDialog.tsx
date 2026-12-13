import { Dialog, DialogBackdrop, DialogClose, DialogContent, DialogDescription, DialogTitle } from '@ui-sdk/react/dialog'
import type { FormEvent, ReactNode } from 'react'
import type { ErrorResponse } from '../api/client.ts'
import { useI18n } from '../i18n/I18nProvider.tsx'
import { ErrorAlert } from './ErrorAlert.tsx'

export function FormDialog({
  open,
  title,
  description,
  error,
  saving,
  submitLabel,
  onOpenChange,
  onSubmit,
  children,
}: {
  open: boolean
  title: string
  description?: string
  error: ErrorResponse | null
  saving: boolean
  submitLabel: string
  onOpenChange: (open: boolean) => void
  onSubmit: () => void
  children: ReactNode
}) {
  const { t } = useI18n()

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    onSubmit()
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogBackdrop />
      <DialogContent className="form-dialog">
        <DialogTitle>{title}</DialogTitle>
        {description ? <DialogDescription>{description}</DialogDescription> : null}
        <form className="form-grid" noValidate onSubmit={submit}>
          {children}
          <ErrorAlert error={error} />
          <div className="form-actions">
            <DialogClose type="button">{t('common.cancel')}</DialogClose>
            <button className="solid-button" type="submit" disabled={saving}>
              {saving ? t('common.saving') : submitLabel}
            </button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  )
}
