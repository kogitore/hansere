import { useEffect } from 'react'
import { Link } from 'react-router'
import { client, type Scorecard } from '../api/client.ts'
import { useApi } from '../components/apiQuery.ts'
import { DataTable } from '../components/DataTable.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import { QueryGate } from '../components/QueryGate.tsx'
import { useI18n } from '../i18n/I18nProvider.tsx'
import { ThinkingSteps, supplierRankingSteps, useThinking } from '../thinking/index.ts'

function RankingTable({ cards }: { cards: Scorecard[] }) {
  const { t } = useI18n()
  return (
    <DataTable caption={t('reports.ranking.caption')}>
      <thead>
        <tr>
          <th scope="col">{t('reports.ranking.rank')}</th>
          <th scope="col">{t('reports.ranking.supplier')}</th>
          <th scope="col">{t('reports.ranking.code')}</th>
          <th scope="col">{t('reports.ranking.composite')}</th>
        </tr>
      </thead>
      <tbody>
        {cards.map((card) => (
          <tr key={card.supplier_id}>
            <td>{card.rank ?? '—'}</td>
            <td>
              {card.supplier_name}
              {card.low_confidence ? <p className="low-confidence">{t('scorecards.list.lowConfidence')}</p> : null}
            </td>
            <td>
              <Link to={`/scorecards/${card.supplier_id}`}>{card.supplier_code}</Link>
            </td>
            <td>{card.composite}</td>
          </tr>
        ))}
      </tbody>
    </DataTable>
  )
}

export function ReportSupplierRankingPage() {
  const { t } = useI18n()
  const cards = useApi((signal) => client.GET('/api/reports/supplier-ranking', { signal }), [])
  const thinking = useThinking()

  useEffect(() => {
    if (cards.status !== 'ready' || cards.data === null) return
    const rows = cards.data
    void thinking.run(supplierRankingSteps({ supplierCount: rows.length }), async () => rows)
  }, [cards.data, cards.status, thinking.run])

  return (
    <div className="page-stack">
      <PageHeader title={t('reports.ranking.title')} />
      {thinking.steps.length > 0 ? <ThinkingSteps steps={thinking.steps} /> : null}
      <QueryGate query={cards} loading={t('reports.ranking.loading')}>
        {(rows) => <RankingTable cards={rows} />}
      </QueryGate>
    </div>
  )
}
