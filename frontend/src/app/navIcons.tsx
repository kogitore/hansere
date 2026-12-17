import {
  BadgeCheck,
  Building,
  Building2,
  ChartBar,
  ChartColumn,
  ChartLine,
  CircleHelp,
  ClipboardList,
  Clock,
  Coins,
  FilePlus,
  Gauge,
  Hourglass,
  LayoutDashboard,
  Package,
  PackageCheck,
  PackageOpen,
  Route,
  Timer,
  TriangleAlert,
  Truck,
  Warehouse,
  type LucideIcon,
} from 'lucide-react'
import type { NavIconName } from './navTree.ts'

export const navIcons: Record<NavIconName, LucideIcon> = {
  dashboard: LayoutDashboard,
  purchaseOrders: ClipboardList,
  newPurchaseOrder: FilePlus,
  shipments: Truck,
  inbound: PackageOpen,
  nonconformances: TriangleAlert,
  shippingMethods: Route,
  leadTimes: Timer,
  receivingSettings: PackageCheck,
  suppliers: Building2,
  approvedSuppliers: BadgeCheck,
  scorecards: Gauge,
  products: Package,
  inventory: Warehouse,
  reports: ChartColumn,
  supplierRanking: ChartBar,
  onTimeTrend: ChartLine,
  leadTimeReport: Hourglass,
  openPoAging: Clock,
  spend: Coins,
  myCompany: Building,
  help: CircleHelp,
}

export function NavIcon({ name }: { name: NavIconName }) {
  const Icon = navIcons[name]
  return <Icon className="nav-icon" aria-hidden="true" focusable="false" />
}
