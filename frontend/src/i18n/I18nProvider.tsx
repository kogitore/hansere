import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { en, loadCatalog, type Catalog } from './catalog.ts'
import { formattersFor, type Formatters } from './format.ts'
import { applyDocumentLocale, readInitialLocale, writeLocale, type Locale } from './locale.ts'
import { applyI18n, t, tn } from './runtime.ts'

export type I18nApi = {
  locale: Locale
  setLocale: (locale: Locale) => Promise<void>
  t: typeof t
  tn: typeof tn
  fmt: Formatters
}

const I18nContext = createContext<I18nApi | null>(null)

function bootState(localeProp: Locale | undefined, catalogProp: Catalog | undefined): { locale: Locale; catalog: Catalog } | null {
  if (localeProp !== undefined && catalogProp !== undefined) return { locale: localeProp, catalog: catalogProp }
  const locale = readInitialLocale()
  if (locale === 'en') return { locale: 'en', catalog: en }
  return null
}

export function I18nProvider({
  children,
  locale: localeProp,
  catalog: catalogProp,
}: {
  children: ReactNode
  locale?: Locale
  catalog?: Catalog
}) {
  const [state, setState] = useState(() => bootState(localeProp, catalogProp))
  const request = useRef(0)

  useEffect(() => {
    if (state !== null) return
    const locale = readInitialLocale()
    const id = request.current + 1
    request.current = id
    void loadCatalog(locale).then((catalog) => {
      if (request.current !== id) return
      setState({ locale, catalog })
    })
  }, [state])

  const setLocale = useCallback((next: Locale) => {
    const id = request.current + 1
    request.current = id
    return loadCatalog(next).then((catalog) => {
      if (request.current !== id) return
      writeLocale(next)
      setState({ locale: next, catalog })
    })
  }, [])

  const value = useMemo<I18nApi | null>(() => {
    if (state === null) return null
    return {
      locale: state.locale,
      setLocale,
      t,
      tn,
      fmt: formattersFor(state.locale),
    }
  }, [setLocale, state])

  if (state !== null) {
    applyI18n(state.locale, state.catalog)
    applyDocumentLocale(state.locale, t('common.documentTitle'))
  }

  if (value === null) return null
  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>
}

export function useI18n(): I18nApi {
  const value = useContext(I18nContext)
  if (value === null) throw new Error('useI18n requires I18nProvider')
  return value
}
