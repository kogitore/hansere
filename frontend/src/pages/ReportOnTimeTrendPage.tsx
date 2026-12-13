import { useEffect } from 'react'
import { client, type OnTimeTrend } from '../api/client.ts'
import { LineChart } from '../charts/LineChart.tsx'
import { useApi } from '../components/apiQuery.ts'
import { PageHeader } from '../components/PageHeader.tsx'
import { QueryGate } from '../components/QueryGate.tsx'
import { useI18n } from '../i18n/I18nProvider.tsx'
import { ThinkingSteps, onTimeTrendSteps, useThinking } from '../thinking/index.ts'

function trendSeries(report: OnTimeTrend) {
  return report.series.map((item) => ({
    id: String(item.supplier_id),
    label: item.supplier_name,
    points: item.points.map((point) => ({
      x: `${point.year}-${String(point.month).padStart(2, '0')}`,
      y: point.rate === null ? null : Number(point.rate),
    })),
  }))
}

export function ReportOnTimeTrendPage() {
  const { t } = useI18n()
  const report = useApi((signal) => client.GET('/api/reports/on-time-trend', { signal }), [])
  const thinking = useThinking()

  useEffect(() => {
    if (report.status !== 'ready' || report.data === null) return
    const data = report.data
    void thinking.run(onTimeTrendSteps({ supplierCount: data.series.length, eventCount: data.event_count }), async () => data)
  }, [report.data, report.status, thinking.run])

  return (
    <div className="page-stack">
      <PageHeader title={t('reports.onTime.title')} />
      <p className="muted">{t('reports.onTime.basis')}</p>
      {thinking.steps.length > 0 ? <ThinkingSteps steps={thinking.steps} /> : null}
      <QueryGate query={report} loading={t('reports.onTime.loading')}>
        {(data) => (
          <LineChart
            title={t('reports.onTime.chartTitle')}
            xLabel={t('reports.onTime.xAxis')}
            yLabel={t('reports.onTime.yAxis')}
            tableCaption={t('reports.onTime.caption')}
            series={trendSeries(data)}
          />
        )}
      </QueryGate>
    </div>
  )
}
