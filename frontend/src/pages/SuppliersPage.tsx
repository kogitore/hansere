import { Button } from '@ui-sdk/react/button'
import { Field, FieldLabel } from '@ui-sdk/react/field'
import { AppSwitch } from '../components/AppSwitch.tsx'
import { useState } from 'react'
import { client, type ErrorResponse, type Supplier, type SupplierCreate, type SupplierUpdate } from '../api/client.ts'
import { useApi } from '../components/apiQuery.ts'
import { CertificatePanel } from '../components/CertificatePanel.tsx'
import { PrivateNotesPanel } from '../components/PrivateNotesPanel.tsx'
import { PublicKeysPanel } from '../components/PublicKeysPanel.tsx'
import { ActiveBadge } from '../components/badges.tsx'
import { DataTable } from '../components/DataTable.tsx'
import { EmptyState } from '../components/EmptyState.tsx'
import { settle } from '../components/errors.ts'
import { FilterBar } from '../components/FilterBar.tsx'
import { IntegerField, TextField } from '../components/fields.tsx'
import { blankToNull } from '../components/format.ts'
import { FormDialog } from '../components/FormDialog.tsx'
import { activeQuery, bindFilters, flagSelected, itemState, useListQuery } from '../components/listQuery.ts'
import { ListPager } from '../components/Pagination.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import { useI18n } from '../i18n/I18nProvider.tsx'
import { ThinkingGate, supplierListSteps } from '../thinking/index.ts'

type DialogMode = { kind: 'new' } | { kind: 'edit'; supplier: Supplier }

export function SuppliersPage() {
  const { t, tn } = useI18n()
  const list = useListQuery()
  const [dialog, setDialog] = useState<DialogMode | null>(null)
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const query = list.text('q').trim()
  const isActive = list.tri('is_active')
  const suppliers = useApi(
    (signal) =>
      client.GET('/api/suppliers', {
        params: {
          query: {
            q: query.length > 0 ? query : undefined,
            ...activeQuery(list.flag('include_inactive'), isActive, false),
            limit: list.limit,
            offset: list.offset,
          },
        },
        signal,
      }),
    [query, list.flag('include_inactive'), isActive, list.limit, list.offset],
  )
  const rows = itemState(suppliers)
  const selected = suppliers.data?.items.find((supplier) => supplier.id === selectedId) ?? null
  const filters = bindFilters(list, ['is_active'])

  return (
    <div className="page-stack">
      <PageHeader
        title={t('suppliers.list.title')}
        actions={
          <Button data-variant="solid" onClick={() => setDialog({ kind: 'new' })}>
            {t('suppliers.list.new')}
          </Button>
        }
      />
      <div className="toolbar">
        <TextField label={t('suppliers.list.search')} type="search" value={list.text('q')} onValueChange={(value) => list.setText('q', value)} />
        <Field>
          <AppSwitch checked={list.flag('include_inactive')} onCheckedChange={(value) => list.setFlag('include_inactive', value)} />
          <FieldLabel>{t('common.includeInactive')}</FieldLabel>
        </Field>
      </div>
      <FilterBar
        columns={[
          {
            id: 'is_active',
            label: t('common.active'),
            multiple: false,
            options: [
              { value: 'true', label: t('common.yes') },
              { value: 'false', label: t('common.no') },
            ],
            selected: flagSelected(isActive),
          },
        ]}
        onChange={filters.onChange}
        onClear={filters.onClear}
        onClearAll={() => list.clearFilters(['is_active'])}
      />
      <ThinkingGate
        query={rows}
        loading={t('suppliers.list.loading')}
        plan={rows.status === 'ready' && rows.data !== null ? supplierListSteps(rows.data) : null}
      >
        {(rows) =>
          rows.length === 0 ? (
            <EmptyState title={t('suppliers.list.empty')} detail={t('suppliers.list.emptyDetail')} />
          ) : (
            <DataTable caption={t('suppliers.list.caption')}>
              <thead>
                <tr>
                  <th scope="col">{t('common.code')}</th>
                  <th scope="col">{t('common.name')}</th>
                  <th scope="col">{t('suppliers.list.contact')}</th>
                  <th scope="col">{t('common.email')}</th>
                  <th scope="col">{t('common.phone')}</th>
                  <th scope="col">{t('suppliers.list.leadTime')}</th>
                  <th scope="col">{t('common.status')}</th>
                  <th scope="col">
                    <span className="sr-only">{t('common.actions')}</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {rows.map((supplier) => (
                  <tr key={supplier.id}>
                    <td className="nowrap">{supplier.code}</td>
                    <td>{supplier.name}</td>
                    <td>{supplier.contact_name ?? '—'}</td>
                    <td>{supplier.email ?? '—'}</td>
                    <td className="nowrap">{supplier.phone ?? '—'}</td>
                    <td className="nowrap">{tn('suppliers.list.leadTimeDays', supplier.lead_time_days)}</td>
                    <td className="nowrap">
                      <ActiveBadge active={supplier.is_active} />
                    </td>
                    <td className="row-actions">
                      <Button aria-label={t('suppliers.list.certificatesFor', { code: supplier.code })} onClick={() => setSelectedId(supplier.id)}>
                        {t('suppliers.list.certificates')}
                      </Button>
                      <Button aria-label={t('suppliers.publicKeys.openFor', { code: supplier.code })} onClick={() => setSelectedId(supplier.id)}>
                        {t('suppliers.publicKeys.open')}
                      </Button>
                      <Button onClick={() => setDialog({ kind: 'edit', supplier })}>{t('common.edit')}</Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </DataTable>
          )
        }
      </ThinkingGate>
      <ListPager
        ready={suppliers.status === 'ready' && suppliers.data !== null}
        page={list.page}
        size={list.size}
        total={suppliers.data?.total ?? 0}
        onPage={list.setPage}
        onSize={list.setSize}
      />
      {dialog ? (
        <SupplierDialog
          key={dialog.kind === 'new' ? 'new' : dialog.supplier.id}
          mode={dialog}
          onOpenChange={(open) => {
            if (!open) setDialog(null)
          }}
          onSaved={() => {
            setDialog(null)
            suppliers.reload()
          }}
        />
      ) : null}
      {selected ? (
        <section className="section-block" aria-label={t('suppliers.list.certificates')}>
          <h2>{t('suppliers.list.certificates')}</h2>
          <CertificatePanel key={selected.id} supplierId={selected.id} scoped />
        </section>
      ) : null}
      {selected ? <PublicKeysPanel key={`public-keys-${selected.id}`} supplierId={selected.id} /> : null}
      {selected ? <PrivateNotesPanel key={`notes-${selected.id}`} subject={{ kind: 'supplier', id: selected.id }} /> : null}
    </div>
  )
}

function SupplierDialog({
  mode,
  onOpenChange,
  onSaved,
}: {
  mode: DialogMode
  onOpenChange: (open: boolean) => void
  onSaved: () => void
}) {
  const existing = mode.kind === 'edit' ? mode.supplier : null
  const [code, setCode] = useState(existing?.code ?? '')
  const [name, setName] = useState(existing?.name ?? '')
  const [contactName, setContactName] = useState(existing?.contact_name ?? '')
  const [email, setEmail] = useState(existing?.email ?? '')
  const [phone, setPhone] = useState(existing?.phone ?? '')
  const [leadTime, setLeadTime] = useState<number | null>(existing?.lead_time_days ?? 7)
  const [active, setActive] = useState(existing?.is_active ?? true)
  const [error, setError] = useState<ErrorResponse | null>(null)
  const [saving, setSaving] = useState(false)
  const { t } = useI18n()

  async function save() {
    if (code.trim().length === 0 || name.trim().length === 0) {
      setError({ code: 'validation', message: t('common.validation.codeAndName') })
      return
    }
    if (leadTime === null || !Number.isInteger(leadTime) || leadTime < 0) {
      setError({ code: 'validation', message: t('suppliers.dialog.leadTimeInvalid') })
      return
    }
    setSaving(true)
    const shared = {
      code: code.trim(),
      name: name.trim(),
      contact_name: blankToNull(contactName),
      email: blankToNull(email),
      phone: blankToNull(phone),
      lead_time_days: leadTime,
    }
    const result =
      existing === null
        ? await settle<Supplier>(client.POST('/api/suppliers', { body: shared satisfies SupplierCreate }))
        : await settle<Supplier>(
            client.PATCH('/api/suppliers/{supplier_id}', {
              params: { path: { supplier_id: existing.id } },
              body: { ...shared, is_active: active } satisfies SupplierUpdate,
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
      title={existing === null ? t('suppliers.dialog.createTitle') : t('suppliers.dialog.editTitle')}
      description={t('suppliers.dialog.unique')}
      error={error}
      saving={saving}
      submitLabel={existing === null ? t('suppliers.dialog.create') : t('common.saveChanges')}
      onOpenChange={onOpenChange}
      onSubmit={() => {
        void save()
      }}
    >
      <TextField label={t('common.code')} value={code} onValueChange={setCode} autoComplete="off" />
      <TextField label={t('common.name')} value={name} onValueChange={setName} autoComplete="organization" />
      <TextField label={t('suppliers.list.contact')} value={contactName} onValueChange={setContactName} autoComplete="name" />
      <TextField label={t('common.email')} type="email" value={email} onValueChange={setEmail} autoComplete="email" />
      <TextField label={t('common.phone')} type="tel" value={phone} onValueChange={setPhone} autoComplete="tel" />
      <IntegerField label={t('suppliers.dialog.leadTime')} value={leadTime} onValueChange={setLeadTime} min={0} />
      {existing ? (
        <Field>
          <AppSwitch checked={active} onCheckedChange={setActive} />
          <FieldLabel>{t('common.active')}</FieldLabel>
        </Field>
      ) : null}
    </FormDialog>
  )
}
