import { Button } from '@ui-sdk/react/button'
import { useEffect } from 'react'
import { useParams, useSearchParams } from 'react-router'
import { client, type components } from '../api/client.ts'
import { useApi } from '../components/apiQuery.ts'
import { PageHeader } from '../components/PageHeader.tsx'
import { QueryGate } from '../components/QueryGate.tsx'
import { useI18n } from '../i18n/I18nProvider.tsx'
import { ThinkingSteps, scorecardSteps, useThinking } from '../thinking/index.ts'
import { dimensionLabel, scoringDimensions, type ScoringDimension } from './weightPreview.ts'

type Scorecard = components['schemas']['Scorecard']
type ScorecardDimension = components['schemas']['ScorecardDimension']

export function scorecardStepInput(rows: readonly Scorecard[]): { supplierNames: string[]; deliveryCount: number } {
  return {
    supplierNames: rows.map((row) => row.supplier_name),
    deliveryCount: rows.reduce((total, row) => total + onTimeSample(row), 0),
  }
}

function onTimeSample(card: Scorecard): number {
  return card.dimensions.find((dimension) => dimension.dimension === 'on_time')?.sample_size ?? 0
}

function dimensionFor(card: Scorecard, code: ScoringDimension): ScorecardDimension | undefined {
  return card.dimensions.find((dimension) => dimension.dimension === code)
}

export function ScorecardFacts({
  card,
  showRank,
  showName,
}: {
  card: Scorecard
  showRank: boolean
  showName: boolean
}) {
  const { t, fmt } = useI18n()
  return (
    <div className="score-facts">
      <div className="score-meta">
        {showName ? <p>{card.supplier_name}</p> : null}
        <p>{card.supplier_code}</p>
        <p>{card.composite}</p>
        {showRank && card.rank !== null ? <p>{t('scorecards.detail.rank', { rank: card.rank })}</p> : null}
        <p>{t('scorecards.detail.window', { start: fmt.date(card.window_start), end: fmt.date(card.as_of) })}</p>
      </div>
      {card.low_confidence ? <p className="low-confidence">{t('scorecards.list.lowConfidence')}</p> : null}
      <div className="score-dimensions">
        {scoringDimensions.map((code) => {
          const dimension = dimensionFor(card, code)
          if (!dimension) return null
          return (
            <div key={code} className="score-dimension" data-dimension={code}>
              <p className="score-dimension-name">{dimensionLabel(code)}</p>
              <p>{dimension.score}</p>
              <p>{dimension.raw ?? '—'}</p>
              <p>{dimension.weight}</p>
              <p>{t('scorecards.detail.sample', { count: dimension.sample_size })}</p>
            </div>
          )
        })}
      </div>
    </div>
  )
}

export function ScorecardDetailPage() {
  const { t } = useI18n()
  const params = useParams()
  const [searchParams] = useSearchParams()
  const supplierId = Number(params.supplierId)
  const valid = Number.isInteger(supplierId) && supplierId > 0
  const asOf = (searchParams.get('as_of') ?? '').trim()
  const card = useApi((signal) => {
    if (!valid) {
      return Promise.resolve({
        error: { code: 'not_found', message: t('scorecards.detail.missing') },
        response: new Response(null, { status: 404 }),
      })
    }
    return client.GET('/api/scorecards/{supplier_id}', {
      params: {
        path: { supplier_id: supplierId },
        query: { as_of: asOf.length > 0 ? asOf : undefined },
      },
      signal,
    })
  }, [supplierId, valid, asOf])
  const thinking = useThinking()

  useEffect(() => {
    if (card.status !== 'ready' || card.data === null) return
    const row = card.data
    void thinking.run(scorecardSteps(scorecardStepInput([row])), async () => row)
  }, [card.data, card.status, thinking.run])

  return (
    <div className="page-stack">
      <PageHeader
        title={card.data?.supplier_name ?? t('scorecards.detail.fallback')}
        back={{ label: t('scorecards.list.title'), to: '/scorecards' }}
        actions={<Button onClick={() => card.reload()}>{t('scorecards.list.recompute')}</Button>}
      />
      {thinking.steps.length > 0 ? <ThinkingSteps steps={thinking.steps} /> : null}
      <QueryGate query={card} loading={t('scorecards.detail.loading')}>
        {(row) => <ScorecardFacts card={row} showRank showName={false} />}
      </QueryGate>
    </div>
  )
}
