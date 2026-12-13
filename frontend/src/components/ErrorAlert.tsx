import type { ErrorResponse } from '../api/client.ts'
import { isMessageKey, type MessageKey } from '../i18n/catalog.ts'
import { useI18n } from '../i18n/I18nProvider.tsx'

function messageKeyFor(code: string): MessageKey | null {
  const exact = `errors.${code}`
  if (isMessageKey(exact)) return exact
  if (code.startsWith('http_')) return 'errors.http'
  return null
}

export function ErrorAlert({ error }: { error: ErrorResponse | null }) {
  const { locale, t } = useI18n()
  if (error === null) return null
  const key = messageKeyFor(error.code)
  const catalogue = key === null ? t('errors.unknown') : t(key)
  const serverMessage = error.message.trim()
  const text = key !== null && locale === 'en' && serverMessage.length > 0 ? serverMessage : catalogue
  return (
    <div className="alert" role="alert" data-error-code={error.code}>
      <p className="alert-message">
        {text}
        {key === null ? <small className="muted">{error.code}</small> : null}
      </p>
    </div>
  )
}
