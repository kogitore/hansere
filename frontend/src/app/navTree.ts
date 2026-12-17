import type { MessageKey } from '../i18n/catalog.ts'
import { t } from '../i18n/runtime.ts'

export type NavIconName =
  | 'dashboard'
  | 'purchaseOrders'
  | 'newPurchaseOrder'
  | 'shipments'
  | 'inbound'
  | 'nonconformances'
  | 'shippingMethods'
  | 'leadTimes'
  | 'receivingSettings'
  | 'suppliers'
  | 'approvedSuppliers'
  | 'scorecards'
  | 'products'
  | 'inventory'
  | 'reports'
  | 'supplierRanking'
  | 'onTimeTrend'
  | 'leadTimeReport'
  | 'openPoAging'
  | 'spend'
  | 'myCompany'
  | 'help'

export type NavLeaf = { to: string; label: MessageKey; icon: NavIconName; end: boolean }
export type NavSection = { label: MessageKey; links: NavLeaf[] }
export type NavItem =
  | { kind: 'link'; id: string; leaf: NavLeaf }
  | { kind: 'menu'; id: string; label: MessageKey; sections: NavSection[] }

function leaf(to: string, label: MessageKey, icon: NavIconName, end = false): NavLeaf {
  return { to, label, icon, end }
}

export const navTree: Record<'core' | 'satellite', NavItem[]> = {
  core: [
    { kind: 'link', id: 'dashboard', leaf: leaf('/', 'nav.dashboard', 'dashboard', true) },
    {
      kind: 'menu',
      id: 'purchasing',
      label: 'nav.menu.purchasing',
      sections: [
        {
          label: 'nav.group.orders',
          links: [leaf('/purchase-orders', 'nav.purchaseOrders', 'purchaseOrders'), leaf('/purchase-orders/new', 'common.newPurchaseOrder', 'newPurchaseOrder')],
        },
        {
          label: 'nav.group.setup',
          links: [
            leaf('/shipping-methods', 'nav.shippingMethods', 'shippingMethods'),
            leaf('/lead-times', 'nav.leadTimes', 'leadTimes'),
          ],
        },
      ],
    },
    {
      kind: 'menu',
      id: 'receiving',
      label: 'nav.menu.receiving',
      sections: [
        {
          label: 'nav.group.inbound',
          links: [
            leaf('/receiving', 'nav.inbound', 'inbound'),
            leaf('/nonconformances', 'nav.nonconformances', 'nonconformances'),
            leaf('/receiving-settings', 'nav.receivingSettings', 'receivingSettings'),
          ],
        },
      ],
    },
    {
      kind: 'menu',
      id: 'suppliers',
      label: 'nav.menu.suppliers',
      sections: [
        {
          label: 'nav.group.suppliers',
          links: [leaf('/suppliers', 'nav.suppliers', 'suppliers'), leaf('/approved-suppliers', 'nav.approvedSuppliers', 'approvedSuppliers')],
        },
        {
          label: 'nav.group.performance',
          links: [leaf('/scorecards', 'nav.scorecards', 'scorecards')],
        },
      ],
    },
    {
      kind: 'menu',
      id: 'products-inventory',
      label: 'nav.menu.productsInventory',
      sections: [
        {
          label: 'nav.group.productsInventory',
          links: [leaf('/products', 'nav.products', 'products'), leaf('/inventory', 'nav.inventory', 'inventory')],
        },
      ],
    },
    {
      kind: 'menu',
      id: 'reports',
      label: 'nav.menu.reports',
      sections: [
        {
          label: 'nav.group.overview',
          links: [leaf('/reports', 'nav.reports', 'reports')],
        },
        {
          label: 'nav.group.reports',
          links: [
            leaf('/reports/supplier-ranking', 'reports.ranking.title', 'supplierRanking'),
            leaf('/reports/on-time-trend', 'reports.onTime.title', 'onTimeTrend'),
            leaf('/reports/lead-time', 'reports.leadTime.title', 'leadTimeReport'),
            leaf('/reports/open-po-aging', 'reports.aging.title', 'openPoAging'),
            leaf('/reports/spend', 'reports.spend.title', 'spend'),
          ],
        },
      ],
    },
    { kind: 'link', id: 'help', leaf: leaf('/help', 'nav.help', 'help') },
  ],
  satellite: [
    {
      kind: 'menu',
      id: 'orders',
      label: 'nav.menu.orders',
      sections: [
        {
          label: 'nav.group.orders',
          links: [leaf('/purchase-orders', 'nav.myPurchaseOrders', 'purchaseOrders')],
        },
        {
          label: 'nav.group.receiving',
          links: [leaf('/shipments', 'nav.shipments', 'shipments'), leaf('/nonconformances', 'nav.nonconformances', 'nonconformances')],
        },
        {
          label: 'nav.group.setup',
          links: [leaf('/shipping-methods', 'nav.shippingMethods', 'shippingMethods')],
        },
      ],
    },
    {
      kind: 'menu',
      id: 'my-company',
      label: 'nav.menu.myCompany',
      sections: [
        {
          label: 'nav.group.myCompany',
          links: [
            leaf('/my-company', 'nav.myCompany', 'myCompany'),
            leaf('/my-scorecard', 'nav.myScorecard', 'scorecards'),
            leaf('/approved-suppliers', 'nav.approvedSuppliers', 'approvedSuppliers'),
          ],
        },
      ],
    },
    { kind: 'link', id: 'help', leaf: leaf('/help', 'nav.help', 'help') },
  ],
}

function leavesOf(item: NavItem): NavLeaf[] {
  if (item.kind === 'link') return [item.leaf]
  return item.sections.flatMap((section) => section.links)
}

function matchesPath(to: string, pathname: string): boolean {
  if (to === '/') return pathname === '/'
  return pathname === to || pathname.startsWith(`${to}/`)
}

export function activeLeaf(items: NavItem[], pathname: string): NavLeaf | undefined {
  let match: NavLeaf | undefined
  for (const item of items) {
    for (const itemLeaf of leavesOf(item)) {
      if (!matchesPath(itemLeaf.to, pathname)) continue
      if (match === undefined || itemLeaf.to.length > match.to.length) match = itemLeaf
    }
  }
  return match
}

export function activeItem(items: NavItem[], pathname: string): NavItem | undefined {
  const leafMatch = activeLeaf(items, pathname)
  if (leafMatch === undefined) return undefined
  return items.find((item) => leavesOf(item).includes(leafMatch))
}

export function showSectionLabel(menuLabel: MessageKey, sectionLabel: MessageKey): boolean {
  return t(menuLabel) !== t(sectionLabel)
}
