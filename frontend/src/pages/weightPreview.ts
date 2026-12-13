import type { components } from '../api/client.ts'
import type { MessageKey } from '../i18n/catalog.ts'
import { t } from '../i18n/runtime.ts'

export type ScoringDimension = components['schemas']['ScoringDimension']

export const scoringDimensions = [
  'quality',
  'price',
  'on_time',
  'fill_rate',
  'lead_time',
  'lead_time_stability',
] as const satisfies readonly ScoringDimension[]

const dimensionKey: Record<ScoringDimension, MessageKey> = {
  quality: 'scorecards.dimension.quality',
  price: 'scorecards.dimension.price',
  on_time: 'scorecards.dimension.onTime',
  fill_rate: 'scorecards.dimension.fillRate',
  lead_time: 'scorecards.dimension.leadTime',
  lead_time_stability: 'scorecards.dimension.leadTimeStability',
}

export function dimensionLabel(dimension: ScoringDimension): string {
  return t(dimensionKey[dimension])
}

export type WeightInput = Record<ScoringDimension, string>

type ParsedWeight = { units: bigint; scale: number }

function parseDecimal(raw: string): ParsedWeight | null {
  const trimmed = raw.trim()
  if (!/^\d+(\.\d+)?$/.test(trimmed)) return null
  const [whole, fraction = ''] = trimmed.split('.')
  const digits = `${whole}${fraction}`.replace(/^0+(?=\d)/, '')
  return { units: BigInt(digits), scale: fraction.length }
}

function divideHalfUp(numerator: bigint, denominator: bigint): bigint {
  const quotient = numerator / denominator
  const remainder = numerator % denominator
  if (remainder * 2n >= denominator) return quotient + 1n
  return quotient
}

function formatCents(cents: bigint): string {
  const negative = cents < 0n
  const absolute = negative ? -cents : cents
  const whole = absolute / 100n
  const fraction = (absolute % 100n).toString().padStart(2, '0')
  return `${negative ? '-' : ''}${whole.toString()}.${fraction}`
}

export function previewWeights(input: WeightInput): { ok: true; weights: WeightInput } | { ok: false } {
  const parsed: ParsedWeight[] = []
  for (const dimension of scoringDimensions) {
    const value = input[dimension]
    if (typeof value !== 'string') return { ok: false }
    const decimal = parseDecimal(value)
    if (decimal === null) return { ok: false }
    parsed.push(decimal)
  }
  const scale = parsed.reduce((max, item) => Math.max(max, item.scale), 0)
  const aligned = parsed.map((item) => item.units * 10n ** BigInt(scale - item.scale))
  const total = aligned.reduce((sum, units) => sum + units, 0n)
  if (total <= 0n) return { ok: false }
  const rounded = aligned.map((units) => divideHalfUp(units * 10000n, total))
  const roundedSum = rounded.reduce((sum, cents) => sum + cents, 0n)
  const residue = 10000n - roundedSum
  let winner = 0
  for (let index = 1; index < scoringDimensions.length; index += 1) {
    const cents = rounded[index] ?? 0n
    const best = rounded[winner] ?? 0n
    const name = scoringDimensions[index] ?? ''
    const bestName = scoringDimensions[winner] ?? ''
    if (cents > best || (cents === best && name < bestName)) winner = index
  }
  const current = rounded[winner] ?? 0n
  rounded[winner] = current + residue
  const weights = {
    quality: formatCents(rounded[0] ?? 0n),
    price: formatCents(rounded[1] ?? 0n),
    on_time: formatCents(rounded[2] ?? 0n),
    fill_rate: formatCents(rounded[3] ?? 0n),
    lead_time: formatCents(rounded[4] ?? 0n),
    lead_time_stability: formatCents(rounded[5] ?? 0n),
  }
  return { ok: true, weights }
}
