import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { createBrowserRouter, RouterProvider } from 'react-router'
import '@ui-sdk/core/web.css'
import './styles/tokens.css'
import './styles/app.css'
import { routes } from './app/routes.tsx'
import { loadCatalog } from './i18n/catalog.ts'
import { I18nProvider } from './i18n/I18nProvider.tsx'
import { applyDocumentLocale, readInitialLocale } from './i18n/locale.ts'
import { applyI18n, t } from './i18n/runtime.ts'

const router = createBrowserRouter(routes())
const root = document.getElementById('root')
if (root === null) {
  throw new Error('root element missing')
}

const locale = readInitialLocale()
const catalog = await loadCatalog(locale)
applyI18n(locale, catalog)
applyDocumentLocale(locale, t('common.documentTitle'))

createRoot(root).render(
  <StrictMode>
    <I18nProvider locale={locale} catalog={catalog}>
      <RouterProvider router={router} />
    </I18nProvider>
  </StrictMode>,
)
