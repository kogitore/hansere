import auth from './locales/zh-Hant/auth.json'
import charts from './locales/zh-Hant/charts.json'
import common from './locales/zh-Hant/common.json'
import compare from './locales/zh-Hant/compare.json'
import dashboard from './locales/zh-Hant/dashboard.json'
import enums from './locales/zh-Hant/enums.json'
import errors from './locales/zh-Hant/errors.json'
import formatCatalog from './locales/zh-Hant/format.json'
import help from './locales/zh-Hant/help.json'
import inventory from './locales/zh-Hant/inventory.json'
import landing from './locales/zh-Hant/landing.json'
import leadTimes from './locales/zh-Hant/leadTimes.json'
import nav from './locales/zh-Hant/nav.json'
import notes from './locales/zh-Hant/notes.json'
import po from './locales/zh-Hant/po.json'
import products from './locales/zh-Hant/products.json'
import quality from './locales/zh-Hant/quality.json'
import receive from './locales/zh-Hant/receive.json'
import receiving from './locales/zh-Hant/receiving.json'
import reports from './locales/zh-Hant/reports.json'
import satellite from './locales/zh-Hant/satellite.json'
import scorecards from './locales/zh-Hant/scorecards.json'
import shipping from './locales/zh-Hant/shipping.json'
import suppliers from './locales/zh-Hant/suppliers.json'
import thinking from './locales/zh-Hant/thinking.json'
import { en, type Catalog } from './catalog.ts'

export const zhHant: Catalog = {
  ...en,
  ...auth,
  ...charts,
  ...common,
  ...compare,
  ...dashboard,
  ...enums,
  ...errors,
  ...formatCatalog,
  ...help,
  ...inventory,
  ...landing,
  ...leadTimes,
  ...nav,
  ...notes,
  ...po,
  ...products,
  ...quality,
  ...receive,
  ...receiving,
  ...reports,
  ...satellite,
  ...scorecards,
  ...shipping,
  ...suppliers,
  ...thinking,
}
