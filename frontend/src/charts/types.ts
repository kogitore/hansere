export type LinePoint = {
  x: string
  y: number | null
}

export type LineSeries = {
  id: string
  label: string
  points: LinePoint[]
}

export type LineChartProps = {
  title: string
  xLabel: string
  yLabel: string
  series: LineSeries[]
  tableCaption: string
}

export type BarItem = {
  id: string
  label: string
  value: number
}

export type BarChartProps = {
  title: string
  xLabel: string
  yLabel: string
  bars: BarItem[]
  tableCaption: string
}

export type HistogramBucket = {
  label: string
  count: number
}

export type BoxHistogramRow = {
  id: string
  label: string
  min: number
  p25: number
  median: number
  p75: number
  max: number
  buckets: HistogramBucket[]
}

export type BoxHistogramProps = {
  title: string
  xLabel: string
  yLabel: string
  rows: BoxHistogramRow[]
  tableCaption: string
}
