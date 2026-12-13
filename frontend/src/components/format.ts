import {
  formatDate as formatLocaleDate,
  formatDateRange,
  formatDateTime as formatLocaleDateTime,
  formatMoneyAmount,
  formatQuantity as formatLocaleQuantity,
  moneyToCents,
} from '../i18n/format.ts'
import { currentLocale, t } from '../i18n/runtime.ts'

export { moneyToCents }

export function centsToMoney(cents: number): string {
  const whole = Math.trunc(Math.abs(cents) / 100)
  const fraction = String(Math.abs(cents) % 100).padStart(2, '0')
  return `${whole}.${fraction}`
}

export function normalizeMoney(value: string): string | null {
  const cents = moneyToCents(value)
  if (cents === null) return null
  return centsToMoney(cents)
}

export function formatMoney(value: string): string {
  return formatMoneyAmount(value, currentLocale())
}

export function formatQuantity(value: number): string {
  return formatLocaleQuantity(value, currentLocale())
}

export function formatSignedQuantity(value: number): string {
  const rendered = formatQuantity(Math.abs(value))
  if (value > 0) return `+${rendered}`
  if (value < 0) return `-${rendered}`
  return rendered
}

export function formatEta(earliest: string | null, latest: string | null): string {
  return formatDateRange(earliest, latest, currentLocale())
}

export function formatIsoRange(earliest: string | null | undefined, latest: string | null | undefined): string {
  if (earliest == null || latest == null) return '\u2014'
  const start = earliest.trim().slice(0, 10)
  const end = latest.trim().slice(0, 10)
  if (start === '' || end === '') return '\u2014'
  return `${start} \u2013 ${end}`
}

export function addCalendarDays(isoDate: string, days: number): string | null {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(isoDate.trim())
  if (!match) return null
  const year = Number(match[1])
  const month = Number(match[2])
  const day = Number(match[3])
  const date = new Date(year, month - 1, day)
  if (date.getFullYear() !== year || date.getMonth() !== month - 1 || date.getDate() !== day) return null
  date.setDate(date.getDate() + days)
  const nextMonth = String(date.getMonth() + 1).padStart(2, '0')
  const nextDay = String(date.getDate()).padStart(2, '0')
  return `${date.getFullYear()}-${nextMonth}-${nextDay}`
}

export function etaPreview(earliest: string | null, latest: string | null): string {
  if (earliest === null || latest === null) return t('format.etaPreviewEmpty')
  return t('format.etaPreview', { earliest, latest })
}

export function taipeiToday(now: Date = new Date()): string {
  const parts = new Intl.DateTimeFormat('en-US', {
    timeZone: 'Asia/Taipei',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).formatToParts(now)
  const year = parts.find((part) => part.type === 'year')?.value ?? '0000'
  const month = parts.find((part) => part.type === 'month')?.value ?? '01'
  const day = parts.find((part) => part.type === 'day')?.value ?? '01'
  return `${year}-${month}-${day}`
}

export function formatDate(value: string | null): string {
  return formatLocaleDate(value, currentLocale())
}

export function formatDateTime(value: string): string {
  return formatLocaleDateTime(value, currentLocale())
}

export function textOrDash(value: string | null | undefined): string {
  if (value === null || value === undefined || value.trim() === '') return '\u2014'
  return value
}

export function blankToNull(value: string): string | null {
  const trimmed = value.trim()
  return trimmed.length === 0 ? null : trimmed
}
