import type { ErrorResponse, HTTPValidationError } from '../api/client.ts'
import { isMessageKey } from '../i18n/catalog.ts'
import { t } from '../i18n/runtime.ts'

export function isErrorResponse(value: unknown): value is ErrorResponse {
  if (typeof value !== 'object' || value === null) return false
  if (!('code' in value) || !('message' in value)) return false
  return typeof value.code === 'string' && typeof value.message === 'string'
}

function isValidationError(value: unknown): value is HTTPValidationError {
  return typeof value === 'object' && value !== null && 'detail' in value
}

function constraintText(type: string, msg: string): string {
  const text = msg.trim()
  if (type === 'greater_than_equal' || /greater than or equal to 0\b/i.test(text)) {
    return t('errors.validation.greater_than_equal')
  }
  if (type === 'missing' || text === 'Field required') return t('errors.validation.missing')
  const stripped = text.replace(/^Value error,\s*/i, '')
  if (type === 'decimal_parsing' || /decimal string/i.test(stripped)) return t('errors.validation.decimal_parsing')
  const key = `errors.validation.${type}`
  if (isMessageKey(key)) return t(key)
  return stripped.length > 0 ? stripped : t('errors.validation.invalid')
}

export function validationLines(error: unknown, labelFor: (field: string) => string): string[] | null {
  if (!isValidationError(error)) return null
  const detail = error.detail
  if (detail === undefined || detail.length === 0) return null
  const lines: string[] = []
  for (const item of detail) {
    const field = [...item.loc].reverse().find((part) => typeof part === 'string' && part !== 'body')
    if (typeof field !== 'string') continue
    lines.push(`${labelFor(field)}: ${constraintText(item.type, item.msg)}`)
  }
  return lines.length > 0 ? lines : null
}

export function toErrorResponse(error: unknown, response?: Response): ErrorResponse {
  if (isErrorResponse(error)) return error
  if (isValidationError(error)) {
    const detail = error.detail?.find((item) => item.msg.trim().length > 0)
    return { code: 'validation', message: detail?.msg ?? t('errors.validation') }
  }
  if (response && !response.ok) {
    const statusText = response.statusText.trim()
    return { code: `http_${response.status}`, message: statusText.length > 0 ? statusText : t('errors.http') }
  }
  if (error instanceof Error && error.message.trim().length > 0) {
    return { code: 'network', message: error.message }
  }
  return { code: 'network', message: t('errors.network') }
}

export type ApiResult<T> = {
  data?: T
  error?: unknown
  response: Response
}

export async function settle<T>(request: Promise<ApiResult<T>>): Promise<{ data: T } | { error: ErrorResponse }> {
  try {
    const result = await request
    if (result.response.ok && result.data !== undefined) return { data: result.data }
    return { error: toErrorResponse(result.error, result.response) }
  } catch (reason) {
    return { error: toErrorResponse(reason) }
  }
}
