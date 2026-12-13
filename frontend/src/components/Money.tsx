import { formatMoney } from './format.ts'

export function Money({ value }: { value: string }) {
  return <span className="money">{formatMoney(value)}</span>
}
