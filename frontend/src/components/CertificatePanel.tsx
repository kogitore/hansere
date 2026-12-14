import { Button } from '@ui-sdk/react/button'
import { useState } from 'react'
import {
  client,
  type CertificateStatus,
  type ErrorResponse,
  type SupplierCertificate,
  type SupplierCertificateCreate,
  type SupplierCertificateUpdate,
} from '../api/client.ts'
import { fetchAllPages } from '../api/pages.ts'
import type { MessageKey } from '../i18n/catalog.ts'
import { useI18n } from '../i18n/I18nProvider.tsx'
import { ThinkingGate, certificateListSteps } from '../thinking/index.ts'
import { useApi } from './apiQuery.ts'
import { CertificateStatusBadge } from './badges.tsx'
import { DataTable } from './DataTable.tsx'
import { EmptyState } from './EmptyState.tsx'
import { settle } from './errors.ts'
import { FilterBar, type FilterColumn } from './FilterBar.tsx'
import { TextField } from './fields.tsx'
import { bindFilters, idOptions, itemState, labelledOptions, numberParams, picked, useListQuery } from './listQuery.ts'
import { ListPager } from './Pagination.tsx'
import { PageHeader } from './PageHeader.tsx'
import { blankToNull, formatDate } from './format.ts'
import { FormDialog } from './FormDialog.tsx'

type DialogMode = { kind: 'new' } | { kind: 'edit'; certificate: SupplierCertificate }

const certificateStatuses = ['valid', 'expiring', 'expired'] as const satisfies readonly CertificateStatus[]

const certificateStatusKey: Record<CertificateStatus, MessageKey> = {
  valid: 'enums.certificateStatus.valid',
  expiring: 'enums.certificateStatus.expiring',
  expired: 'enums.certificateStatus.expired',
}

export function CertificatePanel({ supplierId, scoped, pageTitle }: { supplierId: number; scoped: boolean; pageTitle?: string }) {
  const { t } = useI18n()
  const list = useListQuery('cert')
  const [dialog, setDialog] = useState<DialogMode | null>(null)
  const statuses = list.many('status')
  const supplierIds = list.many('supplier_id')
  const certificates = useApi(
    (signal) =>
      client.GET('/api/supplier-certificates', {
        params: {
          query: {
            supplier_id: scoped ? [supplierId] : numberParams(supplierIds),
            status: picked(statuses, certificateStatuses),
            limit: list.limit,
            offset: list.offset,
          },
        },
        signal,
      }),
    [supplierId, scoped, statuses.join(','), supplierIds.join(','), list.limit, list.offset],
  )
  const suppliers = useApi(
    (signal) => {
      if (scoped) return Promise.resolve({ data: [], response: new Response(null, { status: 200 }) })
      return fetchAllPages((window, next) => client.GET('/api/suppliers', { params: { query: window }, signal: next }), signal)
    },
    [scoped],
  )
  const rows = itemState(certificates)
  const filters = bindFilters(list, [])
  const columns: FilterColumn[] = [
    {
      id: 'status',
      label: t('quality.certificate.columnStatus'),
      multiple: true,
      options: labelledOptions(certificateStatuses, (value) => t(certificateStatusKey[value])),
      selected: statuses,
    },
    ...(scoped
      ? []
      : [
          {
            id: 'supplier_id',
            label: t('quality.list.columnSupplier'),
            multiple: true,
            options: idOptions(suppliers.data ?? [], (supplier) => t('common.codeName', { code: supplier.code, name: supplier.name })),
            selected: supplierIds,
          },
        ]),
  ]

  const addButton = (
    <Button data-variant="solid" onClick={() => setDialog({ kind: 'new' })}>
      {t('quality.certificate.add')}
    </Button>
  )

  return (
    <div className="page-stack">
      {pageTitle === undefined ? (
        <div className="section-actions">{addButton}</div>
      ) : (
        <PageHeader title={pageTitle} actions={addButton} />
      )}
      <FilterBar
        idPrefix="cert-"
        columns={columns}
        onChange={filters.onChange}
        onClear={filters.onClear}
        onClearAll={() => list.clearFilters(scoped ? ['status'] : ['status', 'supplier_id'])}
      />
      <ThinkingGate
        query={rows}
        loading={t('quality.certificate.loading')}
        plan={rows.status === 'ready' && rows.data !== null ? certificateListSteps(rows.data) : null}
      >
        {(rows) =>
          rows.length === 0 ? (
            <EmptyState title={t('quality.certificate.emptyTitle')} detail={t('quality.certificate.emptyDetail')} />
          ) : (
            <DataTable caption={t('quality.certificate.caption')}>
              <thead>
                <tr>
                  <th scope="col">{t('quality.certificate.columnType')}</th>
                  <th scope="col">{t('quality.certificate.columnIdentifier')}</th>
                  <th scope="col">{t('quality.certificate.columnIssued')}</th>
                  <th scope="col">{t('quality.certificate.columnExpires')}</th>
                  <th scope="col">{t('quality.certificate.columnStatus')}</th>
                  <th scope="col">
                    <span className="sr-only">{t('quality.certificate.actions')}</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {rows.map((certificate) => (
                  <tr key={certificate.id}>
                    <td>{certificate.cert_type}</td>
                    <td>{certificate.identifier}</td>
                    <td>{formatDate(certificate.issued_on)}</td>
                    <td>{formatDate(certificate.expires_on)}</td>
                    <td>
                      <CertificateStatusBadge status={certificate.status} />
                    </td>
                    <td className="row-actions">
                      <Button onClick={() => setDialog({ kind: 'edit', certificate })}>{t('quality.certificate.edit')}</Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </DataTable>
          )
        }
      </ThinkingGate>
      <ListPager
        controlId="cert-page-size"
        ready={certificates.status === 'ready' && certificates.data !== null}
        page={list.page}
        size={list.size}
        total={certificates.data?.total ?? 0}
        onPage={list.setPage}
        onSize={list.setSize}
      />
      {dialog ? (
        <CertificateDialog
          key={dialog.kind === 'new' ? 'new' : dialog.certificate.id}
          mode={dialog}
          supplierId={supplierId}
          onOpenChange={(open) => {
            if (!open) setDialog(null)
          }}
          onSaved={() => {
            setDialog(null)
            certificates.reload()
          }}
        />
      ) : null}
    </div>
  )
}

function CertificateDialog({
  mode,
  supplierId,
  onOpenChange,
  onSaved,
}: {
  mode: DialogMode
  supplierId: number
  onOpenChange: (open: boolean) => void
  onSaved: () => void
}) {
  const { t } = useI18n()
  const existing = mode.kind === 'edit' ? mode.certificate : null
  const [certType, setCertType] = useState(existing?.cert_type ?? '')
  const [identifier, setIdentifier] = useState(existing?.identifier ?? '')
  const [issuedOn, setIssuedOn] = useState(existing?.issued_on ?? '')
  const [expiresOn, setExpiresOn] = useState(existing?.expires_on ?? '')
  const [error, setError] = useState<ErrorResponse | null>(null)
  const [saving, setSaving] = useState(false)

  async function save() {
    if (certType.trim().length === 0 || identifier.trim().length === 0) {
      setError({ code: 'validation', message: t('quality.certificate.typeRequired') })
      return
    }
    if (expiresOn.trim().length === 0) {
      setError({ code: 'validation', message: t('quality.certificate.expiresRequired') })
      return
    }
    const issued = blankToNull(issuedOn)
    if (issued !== null && issued > expiresOn) {
      setError({ code: 'validation', message: t('quality.certificate.issuedOrder') })
      return
    }
    setSaving(true)
    const result =
      existing === null
        ? await settle<SupplierCertificate>(
            client.POST('/api/supplier-certificates', {
              body: {
                supplier_id: supplierId,
                cert_type: certType.trim(),
                identifier: identifier.trim(),
                expires_on: expiresOn,
                ...(issued === null ? {} : { issued_on: issued }),
              } satisfies SupplierCertificateCreate,
            }),
          )
        : await settle<SupplierCertificate>(
            client.PATCH('/api/supplier-certificates/{certificate_id}', {
              params: { path: { certificate_id: existing.id } },
              body: {
                cert_type: certType.trim(),
                identifier: identifier.trim(),
                issued_on: issued,
                expires_on: expiresOn,
              } satisfies SupplierCertificateUpdate,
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
      title={existing === null ? t('quality.certificate.add') : t('quality.certificate.editTitle')}
      description={t('quality.certificate.description')}
      error={error}
      saving={saving}
      submitLabel={existing === null ? t('quality.certificate.save') : t('quality.certificate.saveChanges')}
      onOpenChange={onOpenChange}
      onSubmit={() => {
        void save()
      }}
    >
      <TextField label={t('quality.certificate.type')} value={certType} onValueChange={setCertType} autoComplete="off" />
      <TextField label={t('quality.certificate.identifier')} value={identifier} onValueChange={setIdentifier} autoComplete="off" />
      <TextField label={t('quality.certificate.issued')} type="date" value={issuedOn} onValueChange={setIssuedOn} />
      <TextField label={t('quality.certificate.expires')} type="date" value={expiresOn} onValueChange={setExpiresOn} />
    </FormDialog>
  )
}
