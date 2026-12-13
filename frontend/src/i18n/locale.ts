export type Locale = 'en' | 'zh-Hant'

export const LOCALE_STORAGE_KEY = 'hansere.locale'

export function isLocale(value: string | null): value is Locale {
  return value === 'en' || value === 'zh-Hant'
}

export function detectLocale(languages: readonly string[]): Locale {
  for (const tag of languages) {
    const primary = tag.split('-')[0]?.toLowerCase() ?? ''
    if (primary === 'zh') return 'zh-Hant'
  }
  return 'en'
}

function storage(): Storage | null {
  try {
    if (typeof window === 'undefined') return null
    return window.localStorage
  } catch {
    return null
  }
}

export function readStoredLocale(): Locale | null {
  const stored = storage()?.getItem(LOCALE_STORAGE_KEY) ?? null
  return isLocale(stored) ? stored : null
}

function navigatorLanguages(): string[] {
  if (typeof navigator === 'undefined') return []
  const list = navigator.languages
  if (list !== undefined && list.length > 0) return [...list]
  if (navigator.language) return [navigator.language]
  return []
}

export function readInitialLocale(): Locale {
  const stored = readStoredLocale()
  if (stored !== null) return stored
  return detectLocale(navigatorLanguages())
}

export function writeLocale(locale: Locale): void {
  storage()?.setItem(LOCALE_STORAGE_KEY, locale)
}

export function applyDocumentLocale(locale: Locale, title: string): void {
  if (typeof document === 'undefined') return
  document.documentElement.lang = locale
  document.title = title
}
