import { useEffect } from 'react'
import { client, type LeadTimeDistribution } from '../api/client.ts'
import { BoxHistogram } from '../charts/BoxHistogram.tsx'
import { useApi } from '../components/apiQuery.ts'
import { PageHeader } from '../components/PageHeader.tsx'
import { QueryGate } from '../components/QueryGate.tsx'
import { useI18n } from '../i18n/I18nProvider.tsx'
import { ThinkingSteps, leadTimeDistributionSteps, useThinking } from '../thinking/index.ts'

function distributionRows(report: LeadTimeDistribution) {
  return report.rows.map((row) => ({
    id: String(row.supplier_id),
    label: row.supplier_name,
    min: Number(row.minimum),
    p25: Number(row.p25),
    median: Number(row.median),
    p75: Number(row.p75),
    max: Number(row.maximum),
    buckets: [
      { label: '0\u20133', count: row.buckets.days_0_3 },
      { label: '4\u20137', count: row.buckets.days_4_7 },
      { label: '8\u201314', count: row.buckets.days_8_14 },
      { label: '15\u201321', count: row.buckets.days_15_21 },
      { label: '22\u201330', count: row.buckets.days_22_30 },
      { label: '31+', count: row.buckets.days_31_plus },
    ],
  }))
}

export function ReportLeadTimePage() {
  const { t } = useI18n()
  const report = useApi((signal) => client.GET('/api/reports/lead-time-distribution', { signal }), [])
  const thinking = useThinking()

  useEffect(() => {
    if (report.status !== 'ready' || report.data === null) return
    const data = report.data
    void thinking.run(
      leadTimeDistributionSteps({ supplierCount: data.rows.length, eventCount: data.event_count }),
      async () => data,
    )
  }, [report.data, report.status, thinking.run])

  return (
    <div className="page-stack">
      <PageHeader title={t('reports.leadTime.title')} />
      {thinking.steps.length > 0 ? <ThinkingSteps steps={thinking.steps} /> : null}
      <QueryGate query={report} loading={t('reports.leadTime.loading')}>
        {(data) => (
          <BoxHistogram
            title={t('reports.leadTime.chartTitle')}
            xLabel={t('reports.leadTime.xAxis')}
            yLabel={t('reports.leadTime.yAxis')}
            tableCaption={t('reports.leadTime.caption')}
            rows={distributionRows(data)}
          />
        )}
      </QueryGate>
    </div>
  )
}
