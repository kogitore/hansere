import { useEffect } from 'react'
import { client, type OpenPoAging } from '../api/client.ts'
import { BarChart } from '../charts/BarChart.tsx'
import { useApi } from '../components/apiQuery.ts'
import { DataTable } from '../components/DataTable.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import { QueryGate } from '../components/QueryGate.tsx'
import { useI18n } from '../i18n/I18nProvider.tsx'
import { ThinkingSteps, openPoAgingSteps, useThinking } from '../thinking/index.ts'

function agingBars(report: OpenPoAging) {
  return [
    { id: '0-7', label: '0\u20137', value: report.buckets.days_0_7 },
    { id: '8-30', label: '8\u201330', value: report.buckets.days_8_30 },
    { id: '31-60', label: '31\u201360', value: report.buckets.days_31_60 },
    { id: '60+', label: '60+', value: report.buckets.days_60_plus },
  ]
}

export function ReportOpenPoAgingPage() {
  const { t, fmt } = useI18n()
  const report = useApi((signal) => client.GET('/api/reports/open-po-aging', { signal }), [])
  const thinking = useThinking()

  useEffect(() => {
    if (report.status !== 'ready' || report.data === null) return
    const data = report.data
    void thinking.run(openPoAgingSteps({ poCount: data.orders.length, lateCount: data.late.length }), async () => data)
  }, [report.data, report.status, thinking.run])

  return (
    <div className="page-stack">
      <PageHeader title={t('reports.aging.title')} />
      {thinking.steps.length > 0 ? <ThinkingSteps steps={thinking.steps} /> : null}
      <QueryGate query={report} loading={t('reports.aging.loading')}>
        {(data) => (
          <>
            <BarChart
              title={t('reports.aging.chartTitle')}
              xLabel={t('reports.aging.xAxis')}
              yLabel={t('reports.aging.yAxis')}
              tableCaption={t('reports.aging.chartCaption')}
              bars={agingBars(data)}
            />
            <DataTable caption={t('reports.aging.lateCaption')}>
              <thead>
                <tr>
                  <th scope="col">{t('reports.aging.poNumber')}</th>
                  <th scope="col">{t('reports.aging.supplierCode')}</th>
                  <th scope="col">{t('reports.aging.age')}</th>
                  <th scope="col">{t('reports.aging.dueDate')}</th>
                  <th scope="col">{t('reports.aging.daysLate')}</th>
                </tr>
              </thead>
              <tbody>
                {data.late.map((order) => (
                  <tr key={order.purchase_order_id}>
                    <td>{order.po_number}</td>
                    <td>{order.supplier_code}</td>
                    <td>{fmt.quantity(order.age_days)}</td>
                    <td>{fmt.date(order.due_date)}</td>
                    <td>{order.days_late === null ? '—' : fmt.quantity(order.days_late)}</td>
                  </tr>
                ))}
              </tbody>
            </DataTable>
          </>
        )}
      </QueryGate>
    </div>
  )
}
