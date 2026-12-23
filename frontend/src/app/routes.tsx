import { lazy, Suspense, type ComponentType, type ReactNode } from 'react'
import { Outlet, useMatches, type RouteObject } from 'react-router'
import { AuthProvider, useAuth, useCurrentUser } from './AuthProvider.tsx'
import landingPages from '../landing/pages.json'
import { useI18n } from '../i18n/I18nProvider.tsx'
import { DashboardPage } from '../pages/DashboardPage.tsx'
import { AppLayout } from './AppLayout.tsx'
import { RouteFallback } from './RouteFallback.tsx'

function lazyPage<T extends ComponentType>(load: () => Promise<T>) {
  return lazy(() => load().then((component) => ({ default: component })))
}

const LandingPage = lazyPage(() => import('../landing/LandingPage.tsx').then((module) => module.LandingPage))
const LoginPage = lazyPage(() => import('../pages/LoginPage.tsx').then((module) => module.LoginPage))
const ApprovedSuppliersPage = lazyPage(() =>
  import('../pages/ApprovedSuppliersPage.tsx').then((module) => module.ApprovedSuppliersPage),
)
const HelpPage = lazyPage(() => import('../pages/HelpPage.tsx').then((module) => module.HelpPage))
const InventoryPage = lazyPage(() => import('../pages/InventoryPage.tsx').then((module) => module.InventoryPage))
const LeadTimesPage = lazyPage(() => import('../pages/LeadTimesPage.tsx').then((module) => module.LeadTimesPage))
const MyCompanyPage = lazyPage(() => import('../pages/MyCompanyPage.tsx').then((module) => module.MyCompanyPage))
const MyScorecardPage = lazyPage(() => import('../pages/MyScorecardPage.tsx').then((module) => module.MyScorecardPage))
const NonconformancesPage = lazyPage(() =>
  import('../pages/NonconformancesPage.tsx').then((module) => module.NonconformancesPage),
)
const NotFoundPage = lazyPage(() => import('../pages/NotFoundPage.tsx').then((module) => module.NotFoundPage))
const ProductComparePage = lazyPage(() =>
  import('../pages/ProductComparePage.tsx').then((module) => module.ProductComparePage),
)
const ProductsPage = lazyPage(() => import('../pages/ProductsPage.tsx').then((module) => module.ProductsPage))
const ProductDetailPage = lazyPage(() => import('../pages/ProductDetailPage.tsx').then((module) => module.ProductDetailPage))
const NewPurchaseOrderPage = lazyPage(() =>
  import('../pages/NewPurchaseOrderPage.tsx').then((module) => module.NewPurchaseOrderPage),
)
const PurchaseOrderDetailPage = lazyPage(() =>
  import('../pages/PurchaseOrderDetailPage.tsx').then((module) => module.PurchaseOrderDetailPage),
)
const PurchaseOrdersPage = lazyPage(() =>
  import('../pages/PurchaseOrdersPage.tsx').then((module) => module.PurchaseOrdersPage),
)
const ReceivingPage = lazyPage(() => import('../pages/ReceivingPage.tsx').then((module) => module.ReceivingPage))
const ReceivingSettingsPage = lazyPage(() =>
  import('../pages/ReceivingSettingsPage.tsx').then((module) => module.ReceivingSettingsPage),
)
const ReportLeadTimePage = lazyPage(() =>
  import('../pages/ReportLeadTimePage.tsx').then((module) => module.ReportLeadTimePage),
)
const ReportOnTimeTrendPage = lazyPage(() =>
  import('../pages/ReportOnTimeTrendPage.tsx').then((module) => module.ReportOnTimeTrendPage),
)
const ReportOpenPoAgingPage = lazyPage(() =>
  import('../pages/ReportOpenPoAgingPage.tsx').then((module) => module.ReportOpenPoAgingPage),
)
const ReportSpendPage = lazyPage(() => import('../pages/ReportSpendPage.tsx').then((module) => module.ReportSpendPage))
const ReportSupplierRankingPage = lazyPage(() =>
  import('../pages/ReportSupplierRankingPage.tsx').then((module) => module.ReportSupplierRankingPage),
)
const ReportsPage = lazyPage(() => import('../pages/ReportsPage.tsx').then((module) => module.ReportsPage))
const ScorecardDetailPage = lazyPage(() =>
  import('../pages/ScorecardDetailPage.tsx').then((module) => module.ScorecardDetailPage),
)
const ScorecardsPage = lazyPage(() => import('../pages/ScorecardsPage.tsx').then((module) => module.ScorecardsPage))
const ShipmentsPage = lazyPage(() => import('../pages/ShipmentsPage.tsx').then((module) => module.ShipmentsPage))
const ShippingMethodsPage = lazyPage(() =>
  import('../pages/ShippingMethodsPage.tsx').then((module) => module.ShippingMethodsPage),
)
const SuppliersPage = lazyPage(() => import('../pages/SuppliersPage.tsx').then((module) => module.SuppliersPage))

function CoreOnly({ children }: { children: ReactNode }) {
  const user = useCurrentUser()
  const { t } = useI18n()
  if (user.role === 'satellite') {
    return <p className="unavailable">{t('satellite.unavailable.satelliteAccounts')}</p>
  }
  return children
}

function CoreOrMissing({ children }: { children: ReactNode }) {
  const user = useCurrentUser()
  if (user.role === 'satellite') return <NotFoundPage />
  return children
}

function SatelliteOnly({ children }: { children: ReactNode }) {
  const user = useCurrentUser()
  const { t } = useI18n()
  if (user.role === 'core') {
    return <p className="unavailable">{t('satellite.unavailable.coreAccounts')}</p>
  }
  return children
}

function LoginRoute() {
  return (
    <Suspense fallback={<RouteFallback />}>
      <LoginPage />
    </Suspense>
  )
}

function publicPageId(matches: { handle?: unknown }[]): string | undefined {
  for (const match of matches) {
    const handle = match.handle
    if (typeof handle !== 'object' || handle === null) continue
    if (!('auth' in handle) || handle.auth !== 'public') continue
    if (!('pageId' in handle) || typeof handle.pageId !== 'string') continue
    return handle.pageId
  }
  return undefined
}

function ShellOrLanding() {
  const { user } = useAuth()
  const pageId = publicPageId(useMatches())
  if (pageId !== undefined && !(pageId === 'home' && user !== null)) {
    return (
      <Suspense fallback={<RouteFallback />}>
        <LandingPage />
      </Suspense>
    )
  }
  return <AppLayout />
}

function HomeEntry() {
  const { user } = useAuth()
  if (user === null) return null
  return (
    <CoreOnly>
      <DashboardPage />
    </CoreOnly>
  )
}

function PublicSlot() {
  return null
}

function publicRoutes(): RouteObject[] {
  const built: RouteObject[] = []
  for (const page of landingPages) {
    const handle = { auth: 'public' as const, pageId: page.id }
    if (page.id === 'home') {
      built.push({ index: true, handle, element: <HomeEntry /> })
      continue
    }
    const path = page.path.replace(/^\/+|\/+$/g, '')
    if (path === '') continue
    built.push({ path, handle, element: <PublicSlot /> })
  }
  return built
}

function PageOutlet() {
  return (
    <Suspense fallback={<RouteFallback />}>
      <Outlet />
    </Suspense>
  )
}

export function routes(): RouteObject[] {
  return [
    {
      element: <AuthProvider />,
      children: [
        { path: '/login', handle: { auth: 'login' }, element: <LoginRoute /> },
        {
          path: '/',
          element: <ShellOrLanding />,
          children: [
            ...publicRoutes(),
            {
              element: <PageOutlet />,
              children: [
                { path: 'suppliers', element: <CoreOnly><SuppliersPage /></CoreOnly> },
                { path: 'products', element: <CoreOnly><ProductsPage /></CoreOnly> },
                { path: 'products/:id/compare', element: <CoreOnly><ProductComparePage /></CoreOnly> },
                { path: 'products/:id', element: <CoreOnly><ProductDetailPage /></CoreOnly> },
                { path: 'purchase-orders', element: <PurchaseOrdersPage /> },
                { path: 'purchase-orders/new', element: <CoreOnly><NewPurchaseOrderPage /></CoreOnly> },
                { path: 'purchase-orders/:id', element: <PurchaseOrderDetailPage /> },
                { path: 'inventory', element: <CoreOnly><InventoryPage /></CoreOnly> },
                { path: 'shipping-methods', element: <ShippingMethodsPage /> },
                { path: 'receiving', element: <CoreOnly><ReceivingPage /></CoreOnly> },
                { path: 'receiving-settings', element: <CoreOnly><ReceivingSettingsPage /></CoreOnly> },
                { path: 'approved-suppliers', element: <ApprovedSuppliersPage /> },
                { path: 'lead-times', element: <CoreOnly><LeadTimesPage /></CoreOnly> },
                { path: 'shipments', element: <ShipmentsPage /> },
                { path: 'nonconformances', element: <NonconformancesPage /> },
                { path: 'my-company', element: <SatelliteOnly><MyCompanyPage /></SatelliteOnly> },
                { path: 'scorecards', element: <CoreOnly><ScorecardsPage /></CoreOnly> },
                { path: 'scorecards/:supplierId', element: <CoreOnly><ScorecardDetailPage /></CoreOnly> },
                { path: 'my-scorecard', element: <SatelliteOnly><MyScorecardPage /></SatelliteOnly> },
                { path: 'reports', element: <CoreOrMissing><ReportsPage /></CoreOrMissing> },
                { path: 'reports/supplier-ranking', element: <CoreOrMissing><ReportSupplierRankingPage /></CoreOrMissing> },
                { path: 'reports/on-time-trend', element: <CoreOrMissing><ReportOnTimeTrendPage /></CoreOrMissing> },
                { path: 'reports/lead-time', element: <CoreOrMissing><ReportLeadTimePage /></CoreOrMissing> },
                { path: 'reports/open-po-aging', element: <CoreOrMissing><ReportOpenPoAgingPage /></CoreOrMissing> },
                { path: 'reports/spend', element: <CoreOrMissing><ReportSpendPage /></CoreOrMissing> },
                { path: 'help', element: <HelpPage /> },
                { path: '*', element: <NotFoundPage /> },
              ],
            },
          ],
        },
      ],
    },
  ]
}
