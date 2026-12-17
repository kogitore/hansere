import { Field, FieldLabel } from '@ui-sdk/react/field'
import { Input } from '@ui-sdk/react/input'
import { useState } from 'react'
import {
  client,
  type ErrorResponse,
  type ReceivingMode,
  type ReceivingSettings,
  type RejectionReason,
  type SupplierReceivingMode,
} from '../api/client.ts'
import { useApi } from '../components/apiQuery.ts'
import { AppSwitch } from '../components/AppSwitch.tsx'
import { ActiveBadge } from '../components/badges.tsx'
import { DataTable } from '../components/DataTable.tsx'
import { ErrorAlert } from '../components/ErrorAlert.tsx'
import { settle } from '../components/errors.ts'
import { ChoiceField, IntegerField, TextField } from '../components/fields.tsx'
import { FormDialog } from '../components/FormDialog.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import { useRejectionReasons } from '../components/rejectionCodes.tsx'
import { receivingModeKey, receivingStatus } from '../components/receivingCopy.ts'
import { textOrDash } from '../components/format.ts'
import { useToaster } from '../components/ToastProvider.tsx'
import { useI18n } from '../i18n/I18nProvider.tsx'
import {
  ThinkingGate,
  ThinkingSteps,
  receivingSettingsListSteps,
  receivingSettingsSaveSteps,
  useThinking,
} from '../thinking/index.ts'

const modes = ['full', 'sampling', 'skip', 'auto'] as const satisfies readonly ReceivingMode[]

function isReceivingMode(value: string | null): value is ReceivingMode {
  return modes.some((mode) => mode === value)
}

function scorePoint(value: string): string | null {
  const trimmed = value.trim()
  if (!/^\d{1,3}(\.\d)?$/.test(trimmed)) return null
  const number = Number(trimmed)
  if (!Number.isFinite(number) || number < 0 || number > 100) return null
  const [whole, fraction] = trimmed.split('.')
  return `${Number(whole)}.${fraction ?? '0'}`
}

async function loadPage(signal: AbortSignal) {
  const settings = await client.GET('/api/receiving-settings', { signal })
  if (!settings.response.ok || settings.data === undefined) {
    return { data: undefined, error: settings.error, response: settings.response }
  }
  const suppliers = await client.GET('/api/receiving-settings/suppliers', { signal })
  if (!suppliers.response.ok || suppliers.data === undefined) {
    return { data: undefined, error: suppliers.error, response: suppliers.response }
  }
  return {
    data: { settings: settings.data, suppliers: suppliers.data },
    error: undefined,
    response: suppliers.response,
  }
}

export function ReceivingSettingsPage() {
  const { t } = useI18n()
  const page = useApi(loadPage, [])
  const saves = useThinking()
  const [actionError, setActionError] = useState<ErrorResponse | null>(null)
  const plan =
    page.status === 'ready' && page.data !== null
      ? receivingSettingsListSteps({
          suppliers: page.data.suppliers,
          samplePercent: page.data.settings.sample_percent,
          newSupplierDays: page.data.settings.new_supplier_days,
        })
      : null

  async function saveOverride(row: SupplierReceivingMode, value: string | null) {
    setActionError(null)
    const mode = value === 'inherit' || value === null ? null : isReceivingMode(value) ? value : null
    if (value !== 'inherit' && value !== null && !isReceivingMode(value)) return
    const result = await saves.run(
      receivingSettingsSaveSteps({
        name: row.supplier_name,
        samplePercent: page.data?.settings.sample_percent ?? 0,
        newSupplierDays: page.data?.settings.new_supplier_days ?? 0,
      }),
      () =>
        settle<SupplierReceivingMode>(
          client.PUT('/api/suppliers/{supplier_id}/receiving-mode', {
            params: { path: { supplier_id: row.supplier_id } },
            body: { mode },
          }),
        ),
    )
    if ('error' in result) {
      setActionError(result.error)
      return
    }
    page.reload()
  }

  return (
    <div className="page-stack">
      <PageHeader title={t('receive.settings.title')} />
      <ErrorAlert error={actionError} />
      {saves.steps.length > 0 ? <ThinkingSteps steps={saves.steps} /> : null}
      <ThinkingGate query={page} loading={t('receive.settings.loading')} plan={plan}>
        {(data) => (
          <>
            <CompanyForm
              key={data.settings.updated_at}
              settings={data.settings}
              run={saves.run}
              onSaved={() => page.reload()}
            />
            <DataTable caption={t('receive.settings.caption')}>
              <thead>
                <tr>
                  <th scope="col">{t('common.code')}</th>
                  <th scope="col">{t('common.name')}</th>
                  <th scope="col">{t('receive.settings.overrideColumn')}</th>
                  <th scope="col">{t('receive.settings.effective')}</th>
                  <th scope="col">{t('receive.settings.stability')}</th>
                </tr>
              </thead>
              <tbody>
                {data.suppliers.map((row) => (
                  <tr key={row.supplier_id}>
                    <td>{row.supplier_code}</td>
                    <td>{row.supplier_name}</td>
                    <td>
                      <ChoiceField
                        label={t('receive.settings.override', { code: row.supplier_code })}
                        value={row.override_mode ?? 'inherit'}
                        onValueChange={(next) => void saveOverride(row, next)}
                        options={[
                          { value: 'inherit', label: t('receive.settings.inherit') },
                          ...modes.map((mode) => ({ value: mode, label: t(receivingModeKey[mode]) })),
                        ]}
                      />
                    </td>
                    <td>{receivingStatus(t, row.resolved)}</td>
                    <td>{textOrDash(row.resolved.stability_score)}</td>
                  </tr>
                ))}
              </tbody>
            </DataTable>
            <RejectionCodesSection />
          </>
        )}
      </ThinkingGate>
    </div>
  )
}

function CompanyForm({
  settings,
  run,
  onSaved,
}: {
  settings: ReceivingSettings
  run: ReturnType<typeof useThinking>['run']
  onSaved: () => void
}) {
  const { t } = useI18n()
  const toaster = useToaster()
  const [defaultMode, setDefaultMode] = useState<ReceivingMode>(settings.default_mode)
  const [threshold, setThreshold] = useState(settings.auto_skip_threshold)
  const [samplePercent, setSamplePercent] = useState<number | null>(settings.sample_percent)
  const [newSupplierDays, setNewSupplierDays] = useState<number | null>(settings.new_supplier_days)
  const [error, setError] = useState<ErrorResponse | null>(null)
  const [saving, setSaving] = useState(false)

  async function save() {
    const point = scorePoint(threshold)
    if (point === null) {
      setError({ code: 'validation', message: t('receive.settings.thresholdInvalid') })
      return
    }
    if (samplePercent === null || !Number.isInteger(samplePercent) || samplePercent < 1 || samplePercent > 100) {
      setError({ code: 'validation', message: t('receive.settings.samplePercent') })
      return
    }
    if (newSupplierDays === null || !Number.isInteger(newSupplierDays) || newSupplierDays < 0 || newSupplierDays > 3650) {
      setError({ code: 'validation', message: t('receive.settings.newSupplierDays') })
      return
    }
    setSaving(true)
    const result = await run(
      receivingSettingsSaveSteps({ name: t('receive.settings.title'), samplePercent, newSupplierDays }),
      () =>
        settle<ReceivingSettings>(
          client.PUT('/api/receiving-settings', {
            body: {
              default_mode: defaultMode,
              auto_skip_threshold: point,
              sample_percent: samplePercent,
              new_supplier_days: newSupplierDays,
            },
          }),
        ),
    )
    setSaving(false)
    if ('error' in result) {
      setError(result.error)
      return
    }
    setError(null)
    toaster.success(t('receive.settings.saved'))
    onSaved()
  }

  return (
    <form
      className="form-grid"
      noValidate
      onSubmit={(event) => {
        event.preventDefault()
        void save()
      }}
    >
      <ChoiceField
        label={t('receive.settings.defaultMode')}
        value={defaultMode}
        onValueChange={(next) => {
          if (isReceivingMode(next)) setDefaultMode(next)
        }}
        options={modes.map((mode) => ({ value: mode, label: t(receivingModeKey[mode]) }))}
      />
      <TextField label={t('receive.settings.threshold')} value={threshold} onValueChange={setThreshold} />
      <IntegerField
        label={t('receive.settings.samplePercent')}
        value={samplePercent}
        min={1}
        max={100}
        onValueChange={setSamplePercent}
      />
      <IntegerField
        label={t('receive.settings.newSupplierDays')}
        value={newSupplierDays}
        min={0}
        max={3650}
        onValueChange={setNewSupplierDays}
      />
      <ErrorAlert error={error} />
      <div className="form-actions">
        <button className="solid-button" type="submit" disabled={saving}>
          {saving ? t('receive.settings.saving') : t('receive.settings.save')}
        </button>
      </div>
    </form>
  )
}

function RejectionCodesSection() {
  const { t } = useI18n()
  const codes = useRejectionReasons(true)
  const [dialog, setDialog] = useState<RejectionReason | null | undefined>(undefined)
  const [actionError, setActionError] = useState<ErrorResponse | null>(null)

  async function setActive(row: RejectionReason, isActive: boolean) {
    setActionError(null)
    const result = await settle<RejectionReason>(
      client.PATCH('/api/rejection-reasons/{rejection_reason_id}', {
        params: { path: { rejection_reason_id: row.id } },
        body: { is_active: isActive },
      }),
    )
    if ('error' in result) {
      setActionError(result.error)
      return
    }
    codes.reload()
  }

  return (
    <section>
      <h2>{t('receive.codes.title')}</h2>
      <button className="solid-button" type="button" onClick={() => setDialog(null)}>
        {t('receive.codes.add')}
      </button>
      <ErrorAlert error={actionError ?? (codes.status === 'error' ? codes.error : null)} />
      {codes.status !== 'ready' ? null : (
        <DataTable caption={t('receive.codes.title')}>
          <thead>
            <tr>
              <th scope="col">{t('common.code')}</th>
              <th scope="col">{t('common.name')}</th>
              <th scope="col">{t('receive.codes.noteRequired')}</th>
              <th scope="col">{t('common.status')}</th>
              <th scope="col">{t('common.actions')}</th>
            </tr>
          </thead>
          <tbody>
            {codes.items.map((row) => (
              <tr key={row.id}>
                <td>{row.code}</td>
                <td>{row.name}</td>
                <td>{row.requires_note ? t('common.yes') : t('common.no')}</td>
                <td><ActiveBadge active={row.is_active} /></td>
                <td className="row-actions">
                  <button type="button" aria-label={t('receive.codes.edit', { code: row.code })} onClick={() => setDialog(row)}>
                    {t('receive.codes.editAction')}
                  </button>
                  <button
                    type="button"
                    aria-label={
                      row.is_active
                        ? t('receive.codes.deactivate', { code: row.code })
                        : t('receive.codes.activate', { code: row.code })
                    }
                    onClick={() => void setActive(row, !row.is_active)}
                  >
                    {row.is_active ? t('receive.codes.deactivateAction') : t('receive.codes.activateAction')}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </DataTable>
      )}
      {dialog === undefined ? null : (
        <RejectionCodeDialog
          reason={dialog}
          onOpenChange={(open) => {
            if (!open) setDialog(undefined)
          }}
          onSaved={() => {
            setDialog(undefined)
            codes.reload()
          }}
        />
      )}
    </section>
  )
}

function RejectionCodeDialog({
  reason,
  onOpenChange,
  onSaved,
}: {
  reason: RejectionReason | null
  onOpenChange: (open: boolean) => void
  onSaved: () => void
}) {
  const { t } = useI18n()
  const [code, setCode] = useState(reason?.code ?? '')
  const [name, setName] = useState(reason?.name ?? '')
  const [requiresNote, setRequiresNote] = useState(reason?.requires_note ?? false)
  const [sortOrder, setSortOrder] = useState<number | null>(reason?.sort_order ?? 0)
  const [error, setError] = useState<ErrorResponse | null>(null)
  const [saving, setSaving] = useState(false)
  const duplicate = error?.code === 'duplicate_code' ? error.message : null

  async function submit() {
    const trimmedName = name.trim()
    if (trimmedName.length === 0 || sortOrder === null) return
    setSaving(true)
    const result =
      reason === null
        ? await settle<RejectionReason>(
            client.POST('/api/rejection-reasons', {
              body: { code, name: trimmedName, requires_note: requiresNote, sort_order: sortOrder },
            }),
          )
        : await settle<RejectionReason>(
            client.PATCH('/api/rejection-reasons/{rejection_reason_id}', {
              params: { path: { rejection_reason_id: reason.id } },
              body: { name: trimmedName, requires_note: requiresNote, sort_order: sortOrder },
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
      title={reason === null ? t('receive.codes.add') : t('receive.codes.edit', { code: reason.code })}
      error={duplicate === null ? error : null}
      saving={saving}
      submitLabel={t('common.save')}
      onOpenChange={onOpenChange}
      onSubmit={() => void submit()}
    >
      <Field>
        <FieldLabel>{t('common.code')}</FieldLabel>
        <Input value={code} onValueChange={setCode} disabled={reason !== null} aria-invalid={duplicate !== null || undefined} />
      </Field>
      {duplicate === null ? null : <p>{duplicate}</p>}
      <TextField label={t('common.name')} value={name} onValueChange={setName} />
      <Field>
        <FieldLabel>{t('receive.codes.noteRequired')}</FieldLabel>
        <AppSwitch checked={requiresNote} onCheckedChange={setRequiresNote} />
      </Field>
      <IntegerField label={t('receive.codes.sortOrder')} value={sortOrder} min={0} onValueChange={setSortOrder} />
    </FormDialog>
  )
}
