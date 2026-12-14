import { Button } from '@ui-sdk/react/button'
import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { client, type components } from '../api/client.ts'
import { fetchAllPages } from '../api/pages.ts'
import { useApi } from '../components/apiQuery.ts'
import { DataTable } from '../components/DataTable.tsx'
import { EmptyState } from '../components/EmptyState.tsx'
import { toErrorResponse, validationLines } from '../components/errors.ts'
import { FilterBar, type FilterColumn } from '../components/FilterBar.tsx'
import { TextField } from '../components/fields.tsx'
import { bindFilters, flagSelected, idOptions, itemState, labelledOptions, numberParams, picked, useListQuery } from '../components/listQuery.ts'
import { ListPager } from '../components/Pagination.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import { QueryGate } from '../components/QueryGate.tsx'
import { useI18n } from '../i18n/I18nProvider.tsx'
import { ThinkingSteps, scorecardSteps, useThinking } from '../thinking/index.ts'
import { scorecardStepInput } from './ScorecardDetailPage.tsx'
import { dimensionLabel, previewWeights, scoringDimensions, type ScoringDimension, type WeightInput } from './weightPreview.ts'

type Scorecard = components['schemas']['Scorecard']
type ScorecardDimension = components['schemas']['ScorecardDimension']
type ScoringWeights = components['schemas']['ScoringWeights']
type ScoringWeightAuditEntry = components['schemas']['ScoringWeightAuditEntry']

function supplierScorecardPath(supplierId: number, asOf: string): string {
  if (asOf.length === 0) return `/scorecards/${supplierId}`
  return `/scorecards/${supplierId}?as_of=${encodeURIComponent(asOf)}`
}

function dimensionFor(card: Scorecard, code: ScoringDimension): ScorecardDimension | undefined {
  return card.dimensions.find((dimension) => dimension.dimension === code)
}

function ScoreBar({ dimension }: { dimension: ScorecardDimension }) {
  return (
    <div className="score-bar" data-dimension={dimension.dimension}>
      <div className="score-bar-track">
        <div className="score-bar-fill" style={{ width: `${dimension.score}%` }} />
      </div>
      <span className="score-bar-value">{dimension.score}</span>
    </div>
  )
}

function weightsToInput(weights: ScoringWeights): WeightInput {
  return {
    quality: weights.quality,
    price: weights.price,
    on_time: weights.on_time,
    fill_rate: weights.fill_rate,
    lead_time: weights.lead_time,
    lead_time_stability: weights.lead_time_stability,
  }
}

function decimalWeightBody(draft: WeightInput): WeightInput {
  return {
    quality: draft.quality,
    price: draft.price,
    on_time: draft.on_time,
    fill_rate: draft.fill_rate,
    lead_time: draft.lead_time,
    lead_time_stability: draft.lead_time_stability,
  }
}

type SaveAlert = { code: string; lines: string[] }

function weightFieldLabel(field: string): string {
  if ((scoringDimensions as readonly string[]).includes(field)) return dimensionLabel(field as ScoringDimension)
  return field.replaceAll('_', ' ')
}

function alertFrom(error: unknown, response: Response): SaveAlert {
  if (response.status === 422) {
    const lines = validationLines(error, weightFieldLabel)
    if (lines !== null) return { code: 'validation', lines }
  }
  const readable = toErrorResponse(error, response)
  return { code: readable.code, lines: [readable.message] }
}

function WeightsEditor({ onWeightsChanged }: { onWeightsChanged: () => void }) {
  const { t, fmt } = useI18n()
  const audit = useListQuery('audit')
  const dimensions = audit.many('dimension')
  const weightsQuery = useApi((signal) => client.GET('/api/scoring/weights', { signal }), [])
  const auditQuery = useApi(
    (signal) =>
      client.GET('/api/scoring/weights/audit', {
        params: {
          query: {
            dimension: picked(dimensions, scoringDimensions),
            limit: audit.limit,
            offset: audit.offset,
          },
        },
        signal,
      }),
    [dimensions.join(','), audit.limit, audit.offset],
  )
  const auditRows = itemState(auditQuery)
  const auditFilters = bindFilters(audit, [])
  const auditColumns: FilterColumn[] = [
    {
      id: 'dimension',
      label: t('scorecards.weights.dimension'),
      multiple: true,
      options: labelledOptions(scoringDimensions, (value) => dimensionLabel(value)),
      selected: dimensions,
    },
  ]
  const [draft, setDraft] = useState<WeightInput | null>(null)
  const [saveAlert, setSaveAlert] = useState<SaveAlert | null>(null)
  const [saving, setSaving] = useState(false)
  const preview = draft === null ? ({ ok: false } as const) : previewWeights(draft)

  useEffect(() => {
    if (weightsQuery.data === null) return
    setDraft(weightsToInput(weightsQuery.data))
  }, [weightsQuery.data])

  function reloadAfterWeightChange() {
    auditQuery.reload()
    onWeightsChanged()
  }

  async function save() {
    if (draft === null || !preview.ok || saving) return
    setSaving(true)
    setSaveAlert(null)
    const result = await client.PUT('/api/scoring/weights', { body: decimalWeightBody(draft) })
    setSaving(false)
    if (!result.response.ok || result.data === undefined) {
      setSaveAlert(alertFrom(result.error, result.response))
      return
    }
    setDraft(weightsToInput(result.data))
    reloadAfterWeightChange()
  }

  async function reset() {
    if (saving) return
    setSaving(true)
    setSaveAlert(null)
    const result = await client.POST('/api/scoring/weights/reset')
    setSaving(false)
    if (!result.response.ok || result.data === undefined) {
      setSaveAlert(alertFrom(result.error, result.response))
      return
    }
    setDraft(weightsToInput(result.data))
    reloadAfterWeightChange()
  }

  return (
    <section className="section-block" aria-label={t('scorecards.weights.title')}>
      <h2>{t('scorecards.weights.title')}</h2>
      <QueryGate query={weightsQuery} loading={t('scorecards.weights.loading')}>
        {() =>
          draft === null ? null : (
            <form
              className="page-stack"
              noValidate
              onSubmit={(event) => {
                event.preventDefault()
                void save()
              }}
            >
              <div className="weight-grid">
                {scoringDimensions.map((dimension) => (
                  <TextField
                    key={dimension}
                    label={dimensionLabel(dimension)}
                    value={draft[dimension]}
                    autoComplete="off"
                    onValueChange={(value) => {
                      setSaveAlert(null)
                      setDraft((current) => (current === null ? current : { ...current, [dimension]: value }))
                    }}
                  />
                ))}
              </div>
              <div className="weight-preview" role="region" aria-label={t('scorecards.weights.normalized')}>
                {preview.ok ? (
                  scoringDimensions.map((dimension) => (
                    <p key={dimension}>
                      <span>{dimensionLabel(dimension)}</span> <span>{fmt.money(preview.weights[dimension])}</span>
                    </p>
                  ))
                ) : (
                  <p>{t('scorecards.weights.invalid')}</p>
                )}
              </div>
              {saveAlert ? (
                <div className="alert" role="alert" data-error-code={saveAlert.code}>
                  {saveAlert.lines.map((line) => (
                    <p className="alert-message" key={line}>
                      {line}
                    </p>
                  ))}
                </div>
              ) : null}
              <div className="form-actions">
                <Button data-variant="solid" type="submit" disabled={!preview.ok || saving}>
                  {t('common.save')}
                </Button>
                <Button type="button" onClick={() => void reset()} disabled={saving}>
                  {t('scorecards.weights.reset')}
                </Button>
              </div>
            </form>
          )
        }
      </QueryGate>
      <h2>{t('scorecards.weights.changes')}</h2>
      <FilterBar
        idPrefix="audit-"
        columns={auditColumns}
        onChange={auditFilters.onChange}
        onClear={auditFilters.onClear}
        onClearAll={() => audit.clearFilters(['dimension'])}
      />
      <QueryGate query={auditRows} loading={t('scorecards.weights.changesLoading')}>
        {(rows: ScoringWeightAuditEntry[]) =>
          rows.length === 0 ? (
            <EmptyState title={t('scorecards.weights.changesEmpty')} />
          ) : (
            <DataTable caption={t('scorecards.weights.changesCaption')}>
              <thead>
                <tr>
                  <th scope="col">{t('scorecards.weights.changedBy')}</th>
                  <th scope="col">{t('scorecards.weights.dimension')}</th>
                  <th scope="col">{t('scorecards.weights.old')}</th>
                  <th scope="col">{t('scorecards.weights.new')}</th>
                  <th scope="col">{t('scorecards.weights.when')}</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((entry) => (
                  <tr key={entry.id}>
                    <td>{entry.changed_by_display_name}</td>
                    <td>{dimensionLabel(entry.dimension)}</td>
                    <td>{entry.old_weight}</td>
                    <td>{entry.new_weight}</td>
                    <td>{fmt.dateTime(entry.changed_at)}</td>
                  </tr>
                ))}
              </tbody>
            </DataTable>
          )
        }
      </QueryGate>
      <ListPager
        controlId="audit-page-size"
        ready={auditQuery.status === 'ready' && auditQuery.data !== null}
        page={audit.page}
        size={audit.size}
        total={auditQuery.data?.total ?? 0}
        onPage={audit.setPage}
        onSize={audit.setSize}
      />
    </section>
  )
}

export function ScorecardsPage() {
  const { t } = useI18n()
  const list = useListQuery()
  const asOf = list.text('as_of')
  const [asOfInput, setAsOfInput] = useState(asOf)
  const supplierIds = list.many('supplier_id')
  const lowConfidence = list.tri('low_confidence')
  const cards = useApi(
    (signal) =>
      client.GET('/api/scorecards', {
        params: {
          query: {
            as_of: asOf.length > 0 ? asOf : undefined,
            supplier_id: numberParams(supplierIds),
            low_confidence: lowConfidence,
            limit: list.limit,
            offset: list.offset,
          },
        },
        signal,
      }),
    [asOf, supplierIds.join(','), lowConfidence, list.limit, list.offset],
  )
  const suppliers = useApi(
    (signal) => fetchAllPages((window, next) => client.GET('/api/suppliers', { params: { query: window }, signal: next }), signal),
    [],
  )
  const listed = itemState(cards)
  const filters = bindFilters(list, ['low_confidence'])
  const columns: FilterColumn[] = [
    {
      id: 'supplier_id',
      label: t('scorecards.list.supplier'),
      multiple: true,
      options: idOptions(suppliers.data ?? [], (supplier) => t('common.codeName', { code: supplier.code, name: supplier.name })),
      selected: supplierIds,
    },
    {
      id: 'low_confidence',
      label: t('scorecards.list.lowConfidence'),
      multiple: false,
      options: [
        { value: 'true', label: t('common.yes') },
        { value: 'false', label: t('common.no') },
      ],
      selected: flagSelected(lowConfidence),
    },
  ]
  const thinking = useThinking()

  useEffect(() => {
    if (listed.status !== 'ready' || listed.data === null) return
    const rows = listed.data
    void thinking.run(scorecardSteps(scorecardStepInput(rows)), async () => rows)
  }, [listed.data, listed.status, thinking.run])

  function reloadRanking() {
    cards.reload()
  }

  function recompute() {
    if (asOfInput.trim() === asOf) {
      reloadRanking()
      return
    }
    list.setText('as_of', asOfInput.trim())
  }

  return (
    <div className="page-stack">
      <PageHeader title={t('scorecards.list.title')} />
      <div className="toolbar">
        <TextField label={t('scorecards.list.asOf')} value={asOfInput} onValueChange={setAsOfInput} autoComplete="off" placeholder={t('scorecards.list.asOfPlaceholder')} />
        <Button onClick={recompute}>{t('scorecards.list.recompute')}</Button>
      </div>
      <FilterBar
        columns={columns}
        onChange={filters.onChange}
        onClear={filters.onClear}
        onClearAll={() => list.clearFilters(['supplier_id', 'low_confidence'])}
      />
      {thinking.steps.length > 0 ? <ThinkingSteps steps={thinking.steps} /> : null}
      <QueryGate query={listed} loading={t('scorecards.list.loading')}>
        {(rows) =>
          rows.length === 0 ? (
            <EmptyState title={t('scorecards.list.empty')} />
          ) : (
            <DataTable caption={t('scorecards.list.caption')}>
              <thead>
                <tr>
                  <th scope="col">{t('scorecards.list.rank')}</th>
                  <th scope="col">{t('scorecards.list.supplier')}</th>
                  <th scope="col">{t('scorecards.list.code')}</th>
                  <th scope="col">{t('scorecards.list.composite')}</th>
                  {scoringDimensions.map((code) => (
                    <th key={code} scope="col">
                      {dimensionLabel(code)}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((card) => (
                  <tr key={card.supplier_id}>
                    <td>{card.rank ?? '—'}</td>
                    <td>
                      {card.supplier_name}
                      {card.low_confidence ? <p className="low-confidence">{t('scorecards.list.lowConfidence')}</p> : null}
                    </td>
                    <td>
                      <Link to={supplierScorecardPath(card.supplier_id, asOfInput)}>{card.supplier_code}</Link>
                    </td>
                    <td>{card.composite}</td>
                    {scoringDimensions.map((code) => {
                      const dimension = dimensionFor(card, code)
                      return <td key={code}>{dimension ? <ScoreBar dimension={dimension} /> : '—'}</td>
                    })}
                  </tr>
                ))}
              </tbody>
            </DataTable>
          )
        }
      </QueryGate>
      <ListPager
        ready={cards.status === 'ready' && cards.data !== null}
        page={list.page}
        size={list.size}
        total={cards.data?.total ?? 0}
        onPage={list.setPage}
        onSize={list.setSize}
      />
      <WeightsEditor onWeightsChanged={reloadRanking} />
    </div>
  )
}
