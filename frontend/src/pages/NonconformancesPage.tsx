import { Button } from '@ui-sdk/react/button'
import { Field, FieldLabel } from '@ui-sdk/react/field'
import { Textarea } from '@ui-sdk/react/textarea'
import { useState } from 'react'
import { ProductLink } from '../components/ProductLink.tsx'
import {
  client,
  type ErrorResponse,
  type Nonconformance,
  type NonconformanceResponse,
  type NonconformanceStatus,
} from '../api/client.ts'
import { fetchAllPages } from '../api/pages.ts'
import { useCurrentUser } from '../app/AuthProvider.tsx'
import { useApi } from '../components/apiQuery.ts'
import { NonconformanceStatusBadge } from '../components/badges.tsx'
import { DataTable } from '../components/DataTable.tsx'
import { EmptyState } from '../components/EmptyState.tsx'
import { ErrorAlert } from '../components/ErrorAlert.tsx'
import { settle } from '../components/errors.ts'
import { FilterBar, type FilterColumn } from '../components/FilterBar.tsx'
import { formatQuantity } from '../components/format.ts'
import { FormDialog } from '../components/FormDialog.tsx'
import { bindFilters, idOptions, itemState, labelledOptions, numberParams, picked, useListQuery } from '../components/listQuery.ts'
import { ListPager } from '../components/Pagination.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import type { MessageKey } from '../i18n/catalog.ts'
import { RejectionReasonText } from '../components/rejectionCodes.tsx'
import { useI18n } from '../i18n/I18nProvider.tsx'
import { ThinkingGate, nonconformanceListSteps } from '../thinking/index.ts'

const statusValues = ['open', 'responded', 'closed'] as const satisfies readonly NonconformanceStatus[]

const statusKey: Record<NonconformanceStatus, MessageKey> = {
  open: 'enums.nonconformanceStatus.open',
  responded: 'enums.nonconformanceStatus.responded',
  closed: 'enums.nonconformanceStatus.closed',
}

export function NonconformancesPage() {
  const { t } = useI18n()
  const user = useCurrentUser()
  const core = user.role === 'core'
  const list = useListQuery()
  const [responding, setResponding] = useState<Nonconformance | null>(null)
  const [actionError, setActionError] = useState<ErrorResponse | null>(null)
  const statuses = list.many('status')
  const supplierIds = list.many('supplier_id')
  const rows = useApi(
    (signal) =>
      client.GET('/api/nonconformances', {
        params: {
          query: {
            status: picked(statuses, statusValues),
            supplier_id: numberParams(supplierIds),
            limit: list.limit,
            offset: list.offset,
          },
        },
        signal,
      }),
    [statuses.join(','), supplierIds.join(','), list.limit, list.offset],
  )
  const suppliers = useApi(
    (signal) => fetchAllPages((window, next) => client.GET('/api/suppliers', { params: { query: window }, signal: next }), signal),
    [],
  )
  const listed = itemState(rows)
  const filters = bindFilters(list, [])
  const columns: FilterColumn[] = [
    { id: 'status', label: t('quality.list.status'), multiple: true, options: labelledOptions(statusValues, (value) => t(statusKey[value])), selected: statuses },
    ...(core
      ? [
          {
            id: 'supplier_id',
            label: t('quality.list.columnSupplier'),
            multiple: true,
            options: idOptions(suppliers.data ?? [], (supplier) => t('common.codeName', { code: supplier.code, name: supplier.name })),
            selected: supplierIds,
          },
        ]
      : []),
  ]

  async function closeNonconformance(row: Nonconformance) {
    setActionError(null)
    const result = await settle<Nonconformance>(
      client.POST('/api/nonconformances/{nonconformance_id}/close', {
        params: { path: { nonconformance_id: row.id } },
      }),
    )
    if ('error' in result) {
      setActionError(result.error)
      return
    }
    rows.reload()
  }

  return (
    <div className="page-stack">
      <PageHeader title={t('quality.list.title')} />
      <FilterBar
        columns={columns}
        onChange={filters.onChange}
        onClear={filters.onClear}
        onClearAll={() => list.clearFilters(['status', 'supplier_id'])}
      />
      <ErrorAlert error={actionError} />
      <ThinkingGate
        query={listed}
        loading={t('quality.list.loading')}
        plan={listed.status === 'ready' && listed.data !== null ? nonconformanceListSteps(listed.data) : null}
      >
        {(list) =>
          list.length === 0 ? (
            <EmptyState title={t('quality.list.empty')} />
          ) : (
            <DataTable caption={t('quality.list.caption')}>
              <thead>
                <tr>
                  <th scope="col">{t('quality.list.columnNumber')}</th>
                  <th scope="col">{t('quality.list.columnSupplier')}</th>
                  <th scope="col">{t('quality.list.columnSku')}</th>
                  <th scope="col">{t('quality.list.columnQuantity')}</th>
                  <th scope="col">{t('quality.list.columnStatus')}</th>
                  <th scope="col">{t('quality.list.columnReason')}</th>
                  <th scope="col">
                    <span className="sr-only">{t('quality.list.actions')}</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {list.map((row) => (
                  <tr key={row.id}>
                    <td>{row.ncr_number}</td>
                    <td>{row.supplier_name}</td>
                    <td><ProductLink productId={row.product_id}>{row.product_sku}</ProductLink></td>
                    <td>{formatQuantity(row.quantity)}</td>
                    <td>
                      <NonconformanceStatusBadge status={row.status} />
                    </td>
                    <td>
                      <RejectionReasonText rejectionReason={row.rejection_reason} reason={row.reason} />
                    </td>
                    <td className="row-actions">
                      {!core && row.status === 'open' ? (
                        <Button onClick={() => setResponding(row)}>{t('quality.list.respond')}</Button>
                      ) : null}
                      {core && row.status === 'responded' ? (
                        <Button onClick={() => void closeNonconformance(row)}>{t('quality.list.close')}</Button>
                      ) : null}
                    </td>
                  </tr>
                ))}
              </tbody>
            </DataTable>
          )
        }
      </ThinkingGate>
      <ListPager
        ready={rows.status === 'ready' && rows.data !== null}
        page={list.page}
        size={list.size}
        total={rows.data?.total ?? 0}
        onPage={list.setPage}
        onSize={list.setSize}
      />
      {responding ? (
        <RespondDialog
          key={responding.id}
          row={responding}
          onOpenChange={(open) => {
            if (!open) setResponding(null)
          }}
          onSaved={() => {
            setResponding(null)
            rows.reload()
          }}
        />
      ) : null}
    </div>
  )
}

function RespondDialog({
  row,
  onOpenChange,
  onSaved,
}: {
  row: Nonconformance
  onOpenChange: (open: boolean) => void
  onSaved: () => void
}) {
  const { t } = useI18n()
  const [response, setResponse] = useState('')
  const [error, setError] = useState<ErrorResponse | null>(null)
  const [saving, setSaving] = useState(false)

  async function save() {
    if (response.trim().length === 0) {
      setError({ code: 'validation', message: t('quality.respond.required') })
      return
    }
    setSaving(true)
    const result = await settle<Nonconformance>(
      client.POST('/api/nonconformances/{nonconformance_id}/respond', {
        params: { path: { nonconformance_id: row.id } },
        body: { response: response.trim() } satisfies NonconformanceResponse,
      }),
    )
    setSaving(false)
    if ('error' in result) {
      setError(result.error)
      return
    }
    onSaved()
  }

  return (
    <FormDialog
      open
      title={t('quality.respond.title')}
      description={row.ncr_number}
      error={error}
      saving={saving}
      submitLabel={t('quality.respond.submit')}
      onOpenChange={onOpenChange}
      onSubmit={() => {
        void save()
      }}
    >
      <Field>
        <FieldLabel>{t('quality.respond.response')}</FieldLabel>
        <Textarea value={response} onValueChange={setResponse} />
      </Field>
    </FormDialog>
  )
}
