import { Button } from '@ui-sdk/react/button'
import { useEffect } from 'react'
import { client } from '../api/client.ts'
import { useCurrentUser } from '../app/AuthProvider.tsx'
import { useApi } from '../components/apiQuery.ts'
import { EmptyState } from '../components/EmptyState.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import { QueryGate } from '../components/QueryGate.tsx'
import { useI18n } from '../i18n/I18nProvider.tsx'
import { ThinkingSteps, scorecardSteps, useThinking } from '../thinking/index.ts'
import { ScorecardFacts, scorecardStepInput } from './ScorecardDetailPage.tsx'

export function MyScorecardPage() {
  const { t } = useI18n()
  const user = useCurrentUser()
  const supplierId = user.supplier_id
  const card = useApi((signal) => {
    if (supplierId === null) {
      return Promise.resolve({
        error: { code: 'not_found', message: t('scorecards.mine.unlinked') },
        response: new Response(null, { status: 404 }),
      })
    }
    return client.GET('/api/scorecards/{supplier_id}', {
      params: { path: { supplier_id: supplierId } },
      signal,
    })
  }, [supplierId])
  const thinking = useThinking()

  useEffect(() => {
    if (supplierId === null || card.status !== 'ready' || card.data === null) return
    const row = card.data
    void thinking.run(scorecardSteps(scorecardStepInput([row])), async () => row)
  }, [card.data, card.status, supplierId, thinking.run])

  return (
    <div className="page-stack">
      <PageHeader title={t('scorecards.mine.title')} />
      <div className="toolbar">
        <Button onClick={() => card.reload()}>{t('scorecards.list.recompute')}</Button>
      </div>
      {thinking.steps.length > 0 ? <ThinkingSteps steps={thinking.steps} /> : null}
      {supplierId === null ? (
        <EmptyState title={t('scorecards.mine.empty')} />
      ) : (
        <QueryGate query={card} loading={t('scorecards.detail.loading')}>
          {(row) => <ScorecardFacts card={row} showRank={false} showName />}
        </QueryGate>
      )}
    </div>
  )
}
