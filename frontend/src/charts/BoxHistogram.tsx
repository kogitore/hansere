import { formattersFor } from '../i18n/format.ts'
import { currentLocale, t } from '../i18n/runtime.ts'
import type { BoxHistogramProps, BoxHistogramRow } from './types.ts'
import './charts.css'

const AXIS_TITLE_X = 16
const LABEL_LANE_LEFT = AXIS_TITLE_X + 12
const LABEL_GAP = 8
const MAX_LABEL_CHARS = 22
const LABEL_CHAR_PX = 8
const LABEL_WIDTH = MAX_LABEL_CHARS * LABEL_CHAR_PX
const LEFT = LABEL_LANE_LEFT + LABEL_WIDTH + LABEL_GAP
const PLOT_SPAN = 668
const WIDTH = LEFT + PLOT_SPAN
const RIGHT = 16
const TOP = 16
const BOTTOM = 36
const BAND = 48
const HIST_WIDTH = 180
const GAP = 16

function round(value: number): number {
  return Math.round(value * 100) / 100
}

function bucketColumns(rows: BoxHistogramRow[]): string[] {
  const seen = new Set<string>()
  const labels: string[] = []
  for (const row of rows) {
    for (const bucket of row.buckets) {
      if (seen.has(bucket.label)) continue
      seen.add(bucket.label)
      labels.push(bucket.label)
    }
  }
  return labels
}

function countFor(row: BoxHistogramRow, label: string): number {
  return row.buckets.reduce((total, bucket) => (bucket.label === label ? total + bucket.count : total), 0)
}

function clipRowLabel(label: string): { text: string; title: string | null } {
  if (label.length <= MAX_LABEL_CHARS) return { text: label, title: null }
  return { text: `${label.slice(0, MAX_LABEL_CHARS - 1)}…`, title: label }
}

export function BoxHistogram({ title, xLabel, yLabel, rows, tableCaption }: BoxHistogramProps) {
  const fmt = formattersFor(currentLocale())
  const columns = bucketColumns(rows)
  const height = TOP + Math.max(rows.length, 1) * BAND + BOTTOM
  const plotBottom = height - BOTTOM
  const plotRight = WIDTH - RIGHT - (columns.length === 0 ? 0 : HIST_WIDTH + GAP)
  const histLeft = plotRight + GAP
  const extent = rows.flatMap((row) => [row.min, row.p25, row.median, row.p75, row.max])
  const min = extent.length === 0 ? 0 : Math.min(...extent)
  const max = extent.length === 0 ? 0 : Math.max(...extent)
  const counts = rows.flatMap((row) => row.buckets.map((bucket) => bucket.count))
  const maxCount = counts.length === 0 ? 0 : Math.max(...counts)
  const xOf = (value: number) => {
    if (max === min) return (LEFT + plotRight) / 2
    return LEFT + ((value - min) / (max - min)) * (plotRight - LEFT)
  }
  const labelX = (LEFT + (WIDTH - RIGHT)) / 2
  const labelY = (TOP + plotBottom) / 2

  return (
    <div className="chart">
      <svg role="img" aria-label={title} viewBox={`0 0 ${WIDTH} ${height}`} className="chart-svg">
        <line className="chart-axis" x1={LEFT} y1={TOP} x2={LEFT} y2={plotBottom} />
        <line className="chart-axis" x1={LEFT} y1={plotBottom} x2={plotRight} y2={plotBottom} />
        {columns.length > 0 ? (
          <line className="chart-axis" x1={plotRight + GAP / 2} y1={TOP} x2={plotRight + GAP / 2} y2={plotBottom} />
        ) : null}
        {rows.map((row, index) => {
          const mid = TOP + index * BAND + BAND / 2
          const boxH = BAND * 0.46
          const boxY = mid - boxH / 2
          const xMin = xOf(row.min)
          const xMax = xOf(row.max)
          const boxX = Math.min(xOf(row.p25), xOf(row.p75))
          const boxW = Math.abs(xOf(row.p75) - xOf(row.p25))
          const xMed = xOf(row.median)
          const cap = boxH * 0.35
          const clip = clipRowLabel(row.label)
          return (
            <g key={row.id}>
              <text className="chart-row-label" x={LEFT - LABEL_GAP} y={round(mid)} textAnchor="end" dominantBaseline="middle">
                {clip.title === null ? null : <title>{clip.title}</title>}
                {clip.text}
              </text>
              <line className="chart-whisker" x1={round(Math.min(xMin, xMax))} y1={round(mid)} x2={round(Math.max(xMin, xMax))} y2={round(mid)} />
              <line className="chart-whisker" x1={round(xMin)} y1={round(mid - cap)} x2={round(xMin)} y2={round(mid + cap)} />
              <line className="chart-whisker" x1={round(xMax)} y1={round(mid - cap)} x2={round(xMax)} y2={round(mid + cap)} />
              <rect className="chart-box" x={round(boxX)} y={round(boxY)} width={round(boxW)} height={round(boxH)} />
              <line className="chart-median" x1={round(xMed)} y1={round(boxY)} x2={round(xMed)} y2={round(boxY + boxH)} />
              {columns.map((label, column) => {
                const slot = HIST_WIDTH / columns.length
                const barH = maxCount === 0 ? 0 : (countFor(row, label) / maxCount) * (BAND * 0.7)
                const x = histLeft + column * slot + 2
                const y = mid + BAND * 0.32 - barH
                return (
                  <rect
                    key={`${row.id}:${label}`}
                    className="chart-hist"
                    x={round(x)}
                    y={round(y)}
                    width={round(Math.max(slot - 4, 0))}
                    height={round(barH)}
                  />
                )
              })}
            </g>
          )
        })}
        <text className="chart-y-label" x={AXIS_TITLE_X} y={labelY} textAnchor="middle" dominantBaseline="middle" transform={`rotate(-90 ${AXIS_TITLE_X} ${labelY})`}>{yLabel}</text>
        <text className="chart-x-label" x={labelX} y={height - 12} textAnchor="middle" dominantBaseline="middle">{xLabel}</text>
      </svg>
      <table className="chart-table">
        <caption>{tableCaption}</caption>
        <thead>
          <tr>
            <th>{t('charts.table.label')}</th>
            <th>{t('charts.table.min')}</th>
            <th>{t('charts.table.p25')}</th>
            <th>{t('charts.table.median')}</th>
            <th>{t('charts.table.p75')}</th>
            <th>{t('charts.table.max')}</th>
            {columns.map((label) => <th key={label}>{label}</th>)}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.id}>
              <td>{row.label}</td>
              <td>{fmt.quantity(row.min)}</td>
              <td>{fmt.quantity(row.p25)}</td>
              <td>{fmt.quantity(row.median)}</td>
              <td>{fmt.quantity(row.p75)}</td>
              <td>{fmt.quantity(row.max)}</td>
              {columns.map((label) => <td key={label}>{fmt.quantity(countFor(row, label))}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
