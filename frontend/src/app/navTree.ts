import type { MessageKey } from '../i18n/catalog.ts'
import { t } from '../i18n/runtime.ts'

export type NavLeaf = { to: string; label: MessageKey; end: boolean }
export type NavSection = { label: MessageKey; links: NavLeaf[] }
export type NavItem =
  | { kind: 'link'; id: string; leaf: NavLeaf }
  | { kind: 'menu'; id: string; label: MessageKey; sections: NavSection[] }

function leaf(to: string, label: MessageKey, end = false): NavLeaf {
  return { to, label, end }
}

export const navTree: Record<'core' | 'satellite', NavItem[]> = {
  core: [
    { kind: 'link', id: 'dashboard', leaf: leaf('/', 'nav.dashboard', true) },
    {
      kind: 'menu',
      id: 'purchasing',
      label: 'nav.menu.purchasing',
      sections: [
        {
          label: 'nav.group.orders',
          links: [leaf('/purchase-orders', 'nav.purchaseOrders'), leaf('/purchase-orders/new', 'common.newPurchaseOrder')],
        },
        {
          label: 'nav.group.receiving',
          links: [leaf('/shipments', 'nav.shipments'), leaf('/nonconformances', 'nav.nonconformances')],
        },
        {
          label: 'nav.group.setup',
          links: [
            leaf('/shipping-methods', 'nav.shippingMethods'),
            leaf('/lead-times', 'nav.leadTimes'),
            leaf('/receiving-settings', 'nav.receivingSettings'),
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
          links: [leaf('/suppliers', 'nav.suppliers'), leaf('/approved-suppliers', 'nav.approvedSuppliers')],
        },
        {
          label: 'nav.group.performance',
          links: [leaf('/scorecards', 'nav.scorecards')],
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
          links: [leaf('/products', 'nav.products'), leaf('/inventory', 'nav.inventory')],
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
          links: [leaf('/reports', 'nav.reports')],
        },
        {
          label: 'nav.group.reports',
          links: [
            leaf('/reports/supplier-ranking', 'reports.ranking.title'),
            leaf('/reports/on-time-trend', 'reports.onTime.title'),
            leaf('/reports/lead-time', 'reports.leadTime.title'),
            leaf('/reports/open-po-aging', 'reports.aging.title'),
            leaf('/reports/spend', 'reports.spend.title'),
          ],
        },
      ],
    },
    { kind: 'link', id: 'help', leaf: leaf('/help', 'nav.help') },
  ],
  satellite: [
    {
      kind: 'menu',
      id: 'orders',
      label: 'nav.menu.orders',
      sections: [
        {
          label: 'nav.group.orders',
          links: [leaf('/purchase-orders', 'nav.myPurchaseOrders')],
        },
        {
          label: 'nav.group.receiving',
          links: [leaf('/shipments', 'nav.shipments'), leaf('/nonconformances', 'nav.nonconformances')],
        },
        {
          label: 'nav.group.setup',
          links: [leaf('/shipping-methods', 'nav.shippingMethods')],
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
            leaf('/my-company', 'nav.myCompany'),
            leaf('/my-scorecard', 'nav.myScorecard'),
            leaf('/approved-suppliers', 'nav.approvedSuppliers'),
          ],
        },
      ],
    },
    { kind: 'link', id: 'help', leaf: leaf('/help', 'nav.help') },
  ],
}

function leavesOf(item: NavItem): NavLeaf[] {
  if (item.kind === 'link') return [item.leaf]
  return item.sections.flatMap((section) => section.links)
}

export function activeItem(items: NavItem[], pathname: string): NavItem | undefined {
  let match: NavItem | undefined
  let matchLength = -1
  for (const item of items) {
    for (const itemLeaf of leavesOf(item)) {
      const matched = itemLeaf.to === '/'
        ? pathname === '/'
        : pathname === itemLeaf.to || pathname.startsWith(`${itemLeaf.to}/`)
      if (!matched || itemLeaf.to.length <= matchLength) continue
      match = item
      matchLength = itemLeaf.to.length
    }
  }
  return match
}

export function showSectionLabel(menuLabel: MessageKey, sectionLabel: MessageKey): boolean {
  return t(menuLabel) !== t(sectionLabel)
}
