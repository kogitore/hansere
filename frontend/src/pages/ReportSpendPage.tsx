import { Button } from '@ui-sdk/react/button'
import { useEffect, useState } from 'react'
import { client, type SpendGroupBy, type SpendReport } from '../api/client.ts'
import { BarChart } from '../charts/BarChart.tsx'
import { useApi } from '../components/apiQuery.ts'
import { DataTable } from '../components/DataTable.tsx'
import { Money } from '../components/Money.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import { QueryGate } from '../components/QueryGate.tsx'
import { useI18n } from '../i18n/I18nProvider.tsx'
import { ThinkingSteps, spendSteps, useThinking } from '../thinking/index.ts'

function spendBars(report: SpendReport) {
  return report.rows.map((row) => ({
    id: String(row.group_id),
    label: row.group_code,
    value: Number(row.accepted_spend),
  }))
}

export function ReportSpendPage() {
  const { t } = useI18n()
  const [groupBy, setGroupBy] = useState<SpendGroupBy>('supplier')
  const report = useApi(
    (signal) => client.GET('/api/reports/spend', { params: { query: { group_by: groupBy } }, signal }),
    [groupBy],
  )
  const thinking = useThinking()

  useEffect(() => {
    if (report.status !== 'ready' || report.data === null) return
    const data = report.data
    void thinking.run(spendSteps({ groupCount: data.rows.length }), async () => data)
  }, [report.data, report.status, thinking.run])

  return (
    <div className="page-stack">
      <PageHeader title={t('reports.spend.title')} />
      <div className="toolbar">
        <Button aria-pressed={groupBy === 'supplier'} onClick={() => setGroupBy('supplier')}>
          {t('reports.spend.supplier')}
        </Button>
        <Button aria-pressed={groupBy === 'product'} onClick={() => setGroupBy('product')}>
          {t('reports.spend.product')}
        </Button>
      </div>
      {thinking.steps.length > 0 ? <ThinkingSteps steps={thinking.steps} /> : null}
      <QueryGate query={report} loading={t('reports.spend.loading')}>
        {(data) => (
          <>
            <BarChart
              title={t('reports.spend.chartTitle')}
              xLabel={t('reports.spend.xAxis')}
              yLabel={t('reports.spend.yAxis')}
              tableCaption={t('reports.spend.chartCaption')}
              bars={spendBars(data)}
            />
            <DataTable caption={t('reports.spend.tableCaption')}>
              <thead>
                <tr>
                  <th scope="col">{t('reports.spend.group')}</th>
                  <th scope="col">{t('reports.spend.accepted')}</th>
                  <th scope="col">{t('reports.spend.open')}</th>
                </tr>
              </thead>
              <tbody>
                {data.rows.map((row) => (
                  <tr key={row.group_id}>
                    <td>{row.group_code}</td>
                    <td>
                      <Money value={row.accepted_spend} />
                    </td>
                    <td>
                      <Money value={row.open_committed} />
                    </td>
                  </tr>
                ))}
              </tbody>
              <tfoot>
                <tr>
                  <th scope="row">{t('reports.spend.total')}</th>
                  <td>
                    <Money value={data.accepted_spend_total} />
                  </td>
                  <td>
                    <Money value={data.open_committed_total} />
                  </td>
                </tr>
              </tfoot>
            </DataTable>
          </>
        )}
      </QueryGate>
    </div>
  )
}
