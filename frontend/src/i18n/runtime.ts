import { en, type Catalog, type MessageKey, type PluralKey } from './catalog.ts'
import type { Locale } from './locale.ts'

let activeLocale: Locale = 'en'
let activeCatalog: Catalog = en

const pluralRules = new Map<Locale, Intl.PluralRules>()

export function currentLocale(): Locale {
  return activeLocale
}

export function applyI18n(locale: Locale, catalog: Catalog): void {
  activeLocale = locale
  activeCatalog = catalog
}

function rulesFor(locale: Locale): Intl.PluralRules {
  const existing = pluralRules.get(locale)
  if (existing !== undefined) return existing
  const created = new Intl.PluralRules(locale)
  pluralRules.set(locale, created)
  return created
}

function interpolate(template: string, params: Record<string, string | number> | undefined): string {
  if (params === undefined) return template
  return template.replace(/\{([A-Za-z_][A-Za-z0-9_]*)\}/g, (match, name: string) => {
    const value = params[name]
    return value === undefined ? match : String(value)
  })
}

export function t(key: MessageKey, params?: Record<string, string | number>): string {
  const template = activeCatalog[key] ?? en[key]
  return interpolate(template, params)
}

export function tn(key: PluralKey, count: number, params?: Record<string, string | number>): string {
  const category = rulesFor(activeLocale).select(count)
  const suffix = category === 'one' ? '_one' : '_other'
  const pluralKey = `${key}${suffix}` as MessageKey
  return t(pluralKey, { ...params, count })
}
