import type { Locale } from './locale.ts'

const numberTag: Record<Locale, string> = {
  en: 'en-US',
  'zh-Hant': 'zh-TW',
}

const listTag: Record<Locale, string> = {
  en: 'en-GB',
  'zh-Hant': 'zh-TW',
}

export function moneyToCents(value: string): number | null {
  const trimmed = value.trim()
  if (!/^\d+(\.\d{1,2})?$/.test(trimmed)) return null
  const [whole = '0', fraction = ''] = trimmed.split('.')
  return Number(whole) * 100 + Number(fraction.padEnd(2, '0'))
}

function parseCalendarDate(value: string): Date | null {
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(value)
  if (match === null) return null
  return new Date(Number(match[1]), Number(match[2]) - 1, Number(match[3]))
}

function dateFormatter(locale: Locale): Intl.DateTimeFormat {
  if (locale === 'zh-Hant') {
    return new Intl.DateTimeFormat('zh-TW', { year: 'numeric', month: '2-digit', day: '2-digit' })
  }
  return new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric' })
}

function timeFormatter(locale: Locale): Intl.DateTimeFormat {
  const tag = locale === 'zh-Hant' ? 'zh-TW' : 'en-GB'
  return new Intl.DateTimeFormat(tag, { hour: '2-digit', minute: '2-digit', hourCycle: 'h23' })
}

function dateTimeFormatter(): Intl.DateTimeFormat {
  return new Intl.DateTimeFormat('en-GB', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
  })
}

export function formatDate(value: string | null, locale: Locale): string {
  return formattersFor(locale).date(value)
}

export function formatDateTime(value: string, locale: Locale): string {
  return formattersFor(locale).dateTime(value)
}

export function formatDateRange(earliest: string | null, latest: string | null, locale: Locale): string {
  return formattersFor(locale).dateRange(earliest, latest)
}

export function formatQuantity(value: number, locale: Locale): string {
  return formattersFor(locale).quantity(value)
}

export function formatMoneyAmount(value: string, locale: Locale): string {
  return formattersFor(locale).money(value)
}

export function formatPercent(value: number, locale: Locale): string {
  return formattersFor(locale).percent(value)
}

export function formatList(values: readonly string[], locale: Locale): string {
  return formattersFor(locale).list(values)
}

export type Formatters = {
  date: (value: string | null) => string
  dateTime: (value: string) => string
  dateRange: (earliest: string | null, latest: string | null) => string
  quantity: (value: number) => string
  money: (value: string) => string
  percent: (value: number) => string
  list: (values: readonly string[]) => string
}

const cache = new Map<Locale, Formatters>()

export function formattersFor(locale: Locale): Formatters {
  const existing = cache.get(locale)
  if (existing !== undefined) return existing
  const dates = dateFormatter(locale)
  const times = timeFormatter(locale)
  const dateTimes = locale === 'en' ? dateTimeFormatter() : null
  const numbers = new Intl.NumberFormat(numberTag[locale])
  const integers = new Intl.NumberFormat(numberTag[locale], { maximumFractionDigits: 0 })
  const lists = new Intl.ListFormat(listTag[locale], { type: 'conjunction', style: 'long' })
  const built: Formatters = {
    date(value) {
      if (value === null || value.trim() === '') return '\u2014'
      const date = parseCalendarDate(value)
      if (date === null) return value
      return dates.format(date)
    },
    dateTime(value) {
      const date = new Date(value)
      if (Number.isNaN(date.getTime())) return value
      if (dateTimes === null) return `${dates.format(date)} ${times.format(date)}`
      return dateTimes.format(date)
    },
    dateRange(earliest, latest) {
      if (earliest === null || latest === null || earliest.trim() === '' || latest.trim() === '') return '\u2014'
      return `${built.date(earliest)} \u2013 ${built.date(latest)}`
    },
    quantity(value) {
      return numbers.format(value)
    },
    money(value) {
      const cents = moneyToCents(value)
      if (cents === null) return value
      const whole = Math.trunc(cents / 100)
      const fraction = String(cents % 100).padStart(2, '0')
      return `${integers.format(whole)}.${fraction}`
    },
    percent(value) {
      return `${numbers.format(value)}%`
    },
    list(values) {
      return lists.format(values)
    },
  }
  cache.set(locale, built)
  return built
}
