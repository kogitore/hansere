import { formattersFor } from '../i18n/format.ts'
import { currentLocale, t } from '../i18n/runtime.ts'
import type { LineChartProps } from './types.ts'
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

function categories(series: LineChartProps['series']): string[] {
  const seen = new Set<string>()
  const labels: string[] = []
  for (const item of series) {
    for (const point of item.points) {
      if (seen.has(point.x)) continue
      seen.add(point.x)
      labels.push(point.x)
    }
  }
  return labels
}

function placeX(index: number, count: number): number {
  const right = WIDTH - RIGHT
  if (count <= 1) return (LEFT + right) / 2
  return LEFT + (index / (count - 1)) * (right - LEFT)
}

function placeY(value: number, min: number, max: number): number {
  const bottom = HEIGHT - BOTTOM
  if (max === min) return (TOP + bottom) / 2
  return bottom - ((value - min) / (max - min)) * (bottom - TOP)
}

function seriesPath(coords: Array<{ x: number; y: number | null }>): string | null {
  const parts: string[] = []
  let segment: Array<{ x: number; y: number }> = []
  const flush = () => {
    if (segment.length === 0) return
    for (let index = 0; index < segment.length; index += 1) {
      const point = segment[index]
      parts.push(`${index === 0 ? 'M' : 'L'} ${point.x} ${point.y}`)
    }
    if (segment.length === 1) {
      const point = segment[0]
      parts.push(`L ${point.x} ${point.y}`)
    }
    segment = []
  }
  for (const coord of coords) {
    if (coord.y === null) {
      flush()
      continue
    }
    segment.push({ x: coord.x, y: coord.y })
  }
  flush()
  return parts.length === 0 ? null : parts.join(' ')
}

export function LineChart({ title, xLabel, yLabel, series, tableCaption }: LineChartProps) {
  const fmt = formattersFor(currentLocale())
  const labels = categories(series)
  const values = series.flatMap((item) => item.points.flatMap((point) => (point.y === null ? [] : [point.y])))
  const min = values.length === 0 ? 0 : Math.min(...values)
  const max = values.length === 0 ? 0 : Math.max(...values)
  const indexOf = new Map(labels.map((label, index) => [label, index]))
  const plotBottom = HEIGHT - BOTTOM
  const labelX = (LEFT + (WIDTH - RIGHT)) / 2
  const labelY = (TOP + plotBottom) / 2

  return (
    <div className="chart">
      <svg role="img" aria-label={title} viewBox={`0 0 ${WIDTH} ${HEIGHT}`} className="chart-svg">
        <line className="chart-axis" x1={LEFT} y1={TOP} x2={LEFT} y2={plotBottom} />
        <line className="chart-axis" x1={LEFT} y1={plotBottom} x2={WIDTH - RIGHT} y2={plotBottom} />
        {series.map((item, seriesIndex) => {
          const coords = item.points.flatMap((point) => {
            const at = indexOf.get(point.x)
            if (at === undefined) return []
            return [{
              x: round(placeX(at, labels.length)),
              y: point.y === null ? null : round(placeY(point.y, min, max)),
            }]
          })
          const d = seriesPath(coords)
          if (d === null) return null
          return <path key={item.id} className={`chart-line chart-series-${seriesIndex % 6}`} d={d} />
        })}
        <text className="chart-y-label" x={16} y={labelY} textAnchor="middle" dominantBaseline="middle" transform={`rotate(-90 16 ${labelY})`}>{yLabel}</text>
        <text className="chart-x-label" x={labelX} y={HEIGHT - 12} textAnchor="middle" dominantBaseline="middle">{xLabel}</text>
      </svg>
      <table className="chart-table">
        <caption>{tableCaption}</caption>
        <thead>
          <tr>
            <th>{t('charts.table.series')}</th>
            <th>{t('charts.table.x')}</th>
            <th>{t('charts.table.y')}</th>
          </tr>
        </thead>
        <tbody>
          {series.flatMap((item) => item.points.map((point, index) => (
            <tr key={`${item.id}:${index}`}>
              <td>{item.label}</td>
              <td>{point.x}</td>
              <td>{point.y === null ? '—' : fmt.quantity(point.y)}</td>
            </tr>
          )))}
        </tbody>
      </table>
    </div>
  )
}
