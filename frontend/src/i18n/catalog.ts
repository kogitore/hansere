import auth from './locales/en/auth.json'
import charts from './locales/en/charts.json'
import common from './locales/en/common.json'
import compare from './locales/en/compare.json'
import dashboard from './locales/en/dashboard.json'
import enums from './locales/en/enums.json'
import errors from './locales/en/errors.json'
import formatCatalog from './locales/en/format.json'
import help from './locales/en/help.json'
import inventory from './locales/en/inventory.json'
import landing from './locales/en/landing.json'
import leadTimes from './locales/en/leadTimes.json'
import nav from './locales/en/nav.json'
import notes from './locales/en/notes.json'
import po from './locales/en/po.json'
import products from './locales/en/products.json'
import quality from './locales/en/quality.json'
import receive from './locales/en/receive.json'
import receiving from './locales/en/receiving.json'
import reports from './locales/en/reports.json'
import satellite from './locales/en/satellite.json'
import scorecards from './locales/en/scorecards.json'
import shipping from './locales/en/shipping.json'
import suppliers from './locales/en/suppliers.json'
import thinking from './locales/en/thinking.json'
import type { Locale } from './locale.ts'

type EnShape = typeof auth &
  typeof charts &
  typeof common &
  typeof compare &
  typeof dashboard &
  typeof enums &
  typeof errors &
  typeof formatCatalog &
  typeof help &
  typeof inventory &
  typeof landing &
  typeof leadTimes &
  typeof nav &
  typeof notes &
  typeof po &
  typeof products &
  typeof quality &
  typeof receive &
  typeof receiving &
  typeof reports &
  typeof satellite &
  typeof scorecards &
  typeof shipping &
  typeof suppliers &
  typeof thinking

export const en: EnShape = {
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

export type MessageKey = keyof EnShape
export type Catalog = { [K in MessageKey]: string }

type BaseOf<K, Suffix extends string> = K extends `${infer Base}${Suffix}` ? Base : never
export type PluralKey = BaseOf<MessageKey, '_one'> & BaseOf<MessageKey, '_other'>

export function isMessageKey(value: string): value is MessageKey {
  return Object.prototype.hasOwnProperty.call(en, value)
}

export function loadCatalog(locale: Locale): Promise<Catalog> {
  if (locale === 'en') return Promise.resolve(en)
  return import('./zhHant.ts').then((module) => module.zhHant)
}
