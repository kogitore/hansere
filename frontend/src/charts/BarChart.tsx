import { formattersFor } from '../i18n/format.ts'
import { currentLocale, t } from '../i18n/runtime.ts'
import type { BarChartProps } from './types.ts'
import './charts.css'

const WIDTH = 640
const HEIGHT = 320
const LEFT = 52
const RIGHT = 16
const TOP = 16
const BOTTOM = 36

function round(value: number): number {
  return Math.round(value * 100) / 100
}

export function BarChart({ title, xLabel, yLabel, bars, tableCaption }: BarChartProps) {
  const fmt = formattersFor(currentLocale())
  const plotBottom = HEIGHT - BOTTOM
  const plotHeight = plotBottom - TOP
  const plotWidth = WIDTH - RIGHT - LEFT
  const values = bars.map((bar) => bar.value)
  const min = values.length === 0 ? 0 : Math.min(0, ...values)
  const max = values.length === 0 ? 0 : Math.max(0, ...values)
  const range = max - min
  const yOf = (value: number) => {
    if (range === 0) return plotBottom
    return plotBottom - ((value - min) / range) * plotHeight
  }
  const baseline = yOf(0)
  const labelX = (LEFT + WIDTH - RIGHT) / 2
  const labelY = (TOP + plotBottom) / 2

  return (
    <div className="chart">
      <svg role="img" aria-label={title} viewBox={`0 0 ${WIDTH} ${HEIGHT}`} className="chart-svg">
        <line className="chart-axis" x1={LEFT} y1={TOP} x2={LEFT} y2={plotBottom} />
        <line className="chart-axis" x1={LEFT} y1={baseline} x2={WIDTH - RIGHT} y2={baseline} />
        {bars.map((bar, index) => {
          const slot = plotWidth / bars.length
          const barWidth = slot * 0.62
          const x = LEFT + index * slot + (slot - barWidth) / 2
          const valueY = yOf(bar.value)
          const y = Math.min(baseline, valueY)
          const height = Math.abs(baseline - valueY)
          return (
            <rect
              key={bar.id}
              className="chart-bar"
              x={round(x)}
              y={round(y)}
              width={round(barWidth)}
              height={round(height)}
            />
          )
        })}
        <text className="chart-y-label" x={16} y={labelY} textAnchor="middle" dominantBaseline="middle" transform={`rotate(-90 16 ${labelY})`}>{yLabel}</text>
        <text className="chart-x-label" x={labelX} y={HEIGHT - 12} textAnchor="middle" dominantBaseline="middle">{xLabel}</text>
      </svg>
      <table className="chart-table">
        <caption>{tableCaption}</caption>
        <thead>
          <tr>
            <th>{t('charts.table.label')}</th>
            <th>{t('charts.table.value')}</th>
          </tr>
        </thead>
        <tbody>
          {bars.map((bar) => (
            <tr key={bar.id}>
              <td>{bar.label}</td>
              <td>{fmt.quantity(bar.value)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
