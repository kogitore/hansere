import { Button } from '@ui-sdk/react/button'
import { Field, FieldLabel } from '@ui-sdk/react/field'
import { AppSwitch } from '../components/AppSwitch.tsx'
import { useState } from 'react'
import {
  client,
  type ErrorResponse,
  type ShippingMethod,
  type ShippingMethodCreate,
  type ShippingMethodUpdate,
  type ShippingMode,
} from '../api/client.ts'
import { useCurrentUser } from '../app/AuthProvider.tsx'
import { useApi } from '../components/apiQuery.ts'
import { ActiveBadge } from '../components/badges.tsx'
import { DataTable } from '../components/DataTable.tsx'
import { EmptyState } from '../components/EmptyState.tsx'
import { ErrorAlert } from '../components/ErrorAlert.tsx'
import { settle } from '../components/errors.ts'
import { FilterBar, type FilterColumn } from '../components/FilterBar.tsx'
import { ChoiceField, IntegerField, TextField } from '../components/fields.tsx'
import { FormDialog } from '../components/FormDialog.tsx'
import { activeQuery, bindFilters, flagSelected, itemState, labelledOptions, picked, useListQuery } from '../components/listQuery.ts'
import { ListPager } from '../components/Pagination.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import type { MessageKey } from '../i18n/catalog.ts'
import { useI18n } from '../i18n/I18nProvider.tsx'
import {
  ThinkingGate,
  ThinkingSteps,
  shippingMethodListSteps,
  shippingMethodSaveSteps,
  useThinking,
} from '../thinking/index.ts'

const shippingModes = ['truck', 'courier', 'sea', 'air', 'pickup'] as const satisfies readonly ShippingMode[]

const shippingModeKey: Record<ShippingMode, MessageKey> = {
  truck: 'enums.shippingMode.truck',
  courier: 'enums.shippingMode.courier',
  sea: 'enums.shippingMode.sea',
  air: 'enums.shippingMode.air',
  pickup: 'enums.shippingMode.pickup',
}

type DialogMode = { kind: 'new' } | { kind: 'edit'; method: ShippingMethod }

function isShippingMode(value: string | null): value is ShippingMode {
  return shippingModes.some((mode) => mode === value)
}

function transitWindow(min: number, max: number): string {
  return `${min}–${max}`
}

export function ShippingMethodsPage() {
  const { t } = useI18n()
  const user = useCurrentUser()
  const core = user.role === 'core'
  const list = useListQuery()
  const [dialog, setDialog] = useState<DialogMode | null>(null)
  const [actionError, setActionError] = useState<ErrorResponse | null>(null)
  const modes = list.many('mode')
  const isDefault = list.tri('is_default')
  const isActive = list.tri('is_active')
  const methods = useApi(
    (signal) =>
      client.GET('/api/shipping-methods', {
        params: {
          query: {
            mode: picked(modes, shippingModes),
            is_default: isDefault,
            ...activeQuery(false, isActive, core),
            limit: list.limit,
            offset: list.offset,
          },
        },
        signal,
      }),
    [modes.join(','), isDefault, isActive, core, list.limit, list.offset],
  )
  const rows = itemState(methods)
  const filters = bindFilters(list, ['is_default', 'is_active'])
  const columns: FilterColumn[] = [
    { id: 'mode', label: t('shipping.list.mode'), multiple: true, options: labelledOptions(shippingModes, (value) => t(shippingModeKey[value])), selected: modes },
    {
      id: 'is_default',
      label: t('shipping.list.default'),
      multiple: false,
      options: [
        { value: 'true', label: t('common.yes') },
        { value: 'false', label: t('common.no') },
      ],
      selected: flagSelected(isDefault),
    },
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
  ]
  const saves = useThinking()

  async function setActive(method: ShippingMethod, isActive: boolean) {
    setActionError(null)
    const result = await saves.run(
      shippingMethodSaveSteps({
        name: method.name,
        mode: method.mode,
        transitDaysMin: method.transit_days_min,
        transitDaysMax: method.transit_days_max,
      }),
      () =>
        settle<ShippingMethod>(
          client.PATCH('/api/shipping-methods/{shipping_method_id}', {
            params: { path: { shipping_method_id: method.id } },
            body: { is_active: isActive },
          }),
        ),
    )
    if ('error' in result) {
      setActionError(result.error)
      return
    }
    methods.reload()
  }

  return (
    <div className="page-stack">
      <PageHeader
        title={t('shipping.list.title')}
        actions={
          core ? (
            <Button data-variant="solid" onClick={() => setDialog({ kind: 'new' })}>
              {t('shipping.list.new')}
            </Button>
          ) : undefined
        }
      />
      <ErrorAlert error={actionError} />
      <FilterBar
        columns={columns}
        onChange={filters.onChange}
        onClear={filters.onClear}
        onClearAll={() => list.clearFilters(['mode', 'is_default', 'is_active'])}
      />
      {dialog === null && saves.steps.length > 0 ? <ThinkingSteps steps={saves.steps} /> : null}
      <ThinkingGate
        query={rows}
        loading={t('shipping.list.loading')}
        plan={rows.status === 'ready' && rows.data !== null ? shippingMethodListSteps(rows.data) : null}
      >
        {(rows) =>
          rows.length === 0 ? (
            <EmptyState
              title={t('shipping.list.empty')}
              detail={core ? t('shipping.list.emptyCore') : t('shipping.list.emptySatellite')}
            />
          ) : (
            <DataTable caption={t('shipping.list.caption')}>
              <thead>
                <tr>
                  <th scope="col">{t('common.code')}</th>
                  <th scope="col">{t('common.name')}</th>
                  <th scope="col">{t('shipping.list.mode')}</th>
                  <th scope="col">{t('shipping.list.transit')}</th>
                  <th scope="col">{t('shipping.list.default')}</th>
                  <th scope="col">{t('common.active')}</th>
                  {core ? (
                    <th scope="col">
                      <span className="sr-only">{t('common.actions')}</span>
                    </th>
                  ) : null}
                </tr>
              </thead>
              <tbody>
                {rows.map((method) => (
                  <tr key={method.id}>
                    <td>{method.code}</td>
                    <td>{method.name}</td>
                    <td>{t(shippingModeKey[method.mode])}</td>
                    <td>{transitWindow(method.transit_days_min, method.transit_days_max)}</td>
                    <td>{method.is_default ? t('common.yes') : t('common.no')}</td>
                    <td>
                      <ActiveBadge active={method.is_active} />
                    </td>
                    {core ? (
                      <td className="row-actions">
                        <Button aria-label={t('shipping.list.edit', { code: method.code })} onClick={() => setDialog({ kind: 'edit', method })}>
                          {t('common.edit')}
                        </Button>
                        <Button
                          aria-label={method.is_active ? t('shipping.list.disable', { code: method.code }) : t('shipping.list.enable', { code: method.code })}
                          onClick={() => void setActive(method, !method.is_active)}
                        >
                          {method.is_active ? t('common.disable') : t('common.enable')}
                        </Button>
                      </td>
                    ) : null}
                  </tr>
                ))}
              </tbody>
            </DataTable>
          )
        }
      </ThinkingGate>
      <ListPager
        ready={methods.status === 'ready' && methods.data !== null}
        page={list.page}
        size={list.size}
        total={methods.data?.total ?? 0}
        onPage={list.setPage}
        onSize={list.setSize}
      />
      {dialog ? (
        <ShippingMethodDialog
          key={dialog.kind === 'new' ? 'new' : dialog.method.id}
          mode={dialog}
          run={saves.run}
          steps={saves.steps}
          onOpenChange={(open) => {
            if (!open) setDialog(null)
          }}
          onSaved={() => {
            setDialog(null)
            methods.reload()
          }}
        />
      ) : null}
    </div>
  )
}

function ShippingMethodDialog({
  mode,
  run,
  steps,
  onOpenChange,
  onSaved,
}: {
  mode: DialogMode
  run: ReturnType<typeof useThinking>['run']
  steps: ReturnType<typeof useThinking>['steps']
  onOpenChange: (open: boolean) => void
  onSaved: () => void
}) {
  const existing = mode.kind === 'edit' ? mode.method : null
  const [code, setCode] = useState(existing?.code ?? '')
  const [name, setName] = useState(existing?.name ?? '')
  const [shippingMode, setShippingMode] = useState<string | null>(existing?.mode ?? null)
  const [transitMin, setTransitMin] = useState<number | null>(existing?.transit_days_min ?? null)
  const [transitMax, setTransitMax] = useState<number | null>(existing?.transit_days_max ?? null)
  const [isDefault, setIsDefault] = useState(existing?.is_default ?? false)
  const [active, setActive] = useState(existing?.is_active ?? true)
  const [error, setError] = useState<ErrorResponse | null>(null)
  const [saving, setSaving] = useState(false)
  const { t } = useI18n()
  const modeOptions = shippingModes.map((value) => ({ value, label: t(shippingModeKey[value]) }))

  async function save() {
    if (code.trim().length === 0 || name.trim().length === 0) {
      setError({ code: 'validation', message: t('common.validation.codeAndName') })
      return
    }
    if (!isShippingMode(shippingMode)) {
      setError({ code: 'validation', message: t('shipping.dialog.chooseMode') })
      return
    }
    if (
      transitMin === null ||
      transitMax === null ||
      !Number.isInteger(transitMin) ||
      !Number.isInteger(transitMax) ||
      transitMin < 0 ||
      transitMax < 0
    ) {
      setError({ code: 'validation', message: t('shipping.dialog.transitInvalid') })
      return
    }
    setSaving(true)
    const saved = shippingMethodSaveSteps({
      name: name.trim(),
      mode: shippingMode,
      transitDaysMin: transitMin,
      transitDaysMax: transitMax,
    })
    const result = await run(saved, () =>
      existing === null
        ? settle<ShippingMethod>(
            client.POST('/api/shipping-methods', {
              body: {
                code: code.trim(),
                name: name.trim(),
                mode: shippingMode,
                transit_days_min: transitMin,
                transit_days_max: transitMax,
                is_default: isDefault,
              } satisfies ShippingMethodCreate,
            }),
          )
        : settle<ShippingMethod>(
            client.PATCH('/api/shipping-methods/{shipping_method_id}', {
              params: { path: { shipping_method_id: existing.id } },
              body: {
                code: code.trim(),
                name: name.trim(),
                mode: shippingMode,
                transit_days_min: transitMin,
                transit_days_max: transitMax,
                is_default: isDefault,
                is_active: active,
              } satisfies ShippingMethodUpdate,
            }),
          ),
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
      title={existing === null ? t('shipping.dialog.createTitle') : t('shipping.dialog.editTitle')}
      description={t('shipping.dialog.unique')}
      error={error}
      saving={saving}
      submitLabel={existing === null ? t('shipping.dialog.create') : t('common.saveChanges')}
      onOpenChange={onOpenChange}
      onSubmit={() => {
        void save()
      }}
    >
      {steps.length > 0 ? <ThinkingSteps steps={steps} /> : null}
      <TextField label={t('common.code')} value={code} onValueChange={setCode} autoComplete="off" />
      <TextField label={t('common.name')} value={name} onValueChange={setName} />
      <ChoiceField
        label={t('shipping.dialog.mode')}
        value={shippingMode}
        onValueChange={setShippingMode}
        options={modeOptions}
        placeholder={t('shipping.dialog.chooseMode')}
      />
      <IntegerField label={t('shipping.dialog.minDays')} value={transitMin} onValueChange={setTransitMin} min={0} />
      <IntegerField label={t('shipping.dialog.maxDays')} value={transitMax} onValueChange={setTransitMax} min={0} />
      <Field>
        <AppSwitch checked={isDefault} onCheckedChange={setIsDefault} />
        <FieldLabel>{t('shipping.dialog.default')}</FieldLabel>
      </Field>
      {existing ? (
        <Field>
          <AppSwitch checked={active} onCheckedChange={setActive} />
          <FieldLabel>{t('common.active')}</FieldLabel>
        </Field>
      ) : null}
    </FormDialog>
  )
}
