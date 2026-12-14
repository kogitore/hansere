import { Button } from '@ui-sdk/react/button'
import { Field, FieldLabel } from '@ui-sdk/react/field'
import { Switch } from '@ui-sdk/react/switch'
import { useState } from 'react'
import { ProductLink } from '../components/ProductLink.tsx'
import {
  client,
  type ApprovedSupplier,
  type ApprovedSupplierCreate,
  type ApprovedSupplierUpdate,
  type ErrorResponse,
  type Product,
  type ShippingMethod,
  type Supplier,
} from '../api/client.ts'
import { fetchAllPages } from '../api/pages.ts'
import { useCurrentUser } from '../app/AuthProvider.tsx'
import { useApi } from '../components/apiQuery.ts'
import { ActiveBadge } from '../components/badges.tsx'
import { DataTable } from '../components/DataTable.tsx'
import { EmptyState } from '../components/EmptyState.tsx'
import { ErrorAlert } from '../components/ErrorAlert.tsx'
import { settle } from '../components/errors.ts'
import { FilterBar, type FilterColumn } from '../components/FilterBar.tsx'
import { ChoiceField, IntegerField, TextField } from '../components/fields.tsx'
import { normalizeMoney } from '../components/format.ts'
import { FormDialog } from '../components/FormDialog.tsx'
import { activeQuery, bindFilters, flagSelected, idOptions, itemState, numberParams, useListQuery } from '../components/listQuery.ts'
import { Money } from '../components/Money.tsx'
import { ListPager } from '../components/Pagination.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import { useI18n } from '../i18n/I18nProvider.tsx'
import { t as translate } from '../i18n/runtime.ts'
import {
  ThinkingGate,
  ThinkingSteps,
  approvedSupplierListSteps,
  approvedSupplierSaveSteps,
  useThinking,
} from '../thinking/index.ts'

type DialogMode = { kind: 'new' } | { kind: 'edit'; row: ApprovedSupplier }

export function ApprovedSuppliersPage() {
  const { t, fmt } = useI18n()
  const user = useCurrentUser()
  const core = user.role === 'core'
  const list = useListQuery()
  const [dialog, setDialog] = useState<DialogMode | null>(null)
  const productIds = list.many('product_id')
  const supplierIds = list.many('supplier_id')
  const methodIds = list.many('shipping_method_id')
  const isActive = list.tri('is_active')
  const rows = useApi(
    (signal) =>
      client.GET('/api/approved-suppliers', {
        params: {
          query: {
            product_id: numberParams(productIds),
            supplier_id: numberParams(supplierIds),
            shipping_method_id: numberParams(methodIds),
            ...activeQuery(false, isActive, core),
            limit: list.limit,
            offset: list.offset,
          },
        },
        signal,
      }),
    [productIds.join(','), supplierIds.join(','), methodIds.join(','), isActive, core, list.limit, list.offset],
  )
  const products = useApi((signal) => {
    if (!core) return Promise.resolve({ data: [] as Product[], response: new Response(null, { status: 200 }) })
    return fetchAllPages((window, next) => client.GET('/api/products', { params: { query: { include_inactive: true, ...window } }, signal: next }), signal)
  }, [core])
  const suppliers = useApi((signal) => {
    if (!core) return Promise.resolve({ data: [] as Supplier[], response: new Response(null, { status: 200 }) })
    return fetchAllPages((window, next) => client.GET('/api/suppliers', { params: { query: { include_inactive: true, ...window } }, signal: next }), signal)
  }, [core])
  const methods = useApi((signal) => {
    if (!core) return Promise.resolve({ data: [] as ShippingMethod[], response: new Response(null, { status: 200 }) })
    return fetchAllPages((window, next) => client.GET('/api/shipping-methods', { params: { query: window }, signal: next }), signal)
  }, [core])
  const listed = itemState(rows)
  const filters = bindFilters(list, ['is_active'])
  const columns: FilterColumn[] = [
    {
      id: 'product_id',
      label: t('suppliers.approved.filter'),
      multiple: true,
      options: idOptions(products.data ?? [], (product) => t('common.codeName', { code: product.sku, name: product.name })),
      selected: productIds,
    },
    ...(core
      ? [
          {
            id: 'supplier_id',
            label: t('suppliers.approved.supplier'),
            multiple: true,
            options: idOptions(suppliers.data ?? [], (supplier) => t('common.codeName', { code: supplier.code, name: supplier.name })),
            selected: supplierIds,
          },
        ]
      : []),
    {
      id: 'shipping_method_id',
      label: t('suppliers.approved.shippingMethod'),
      multiple: true,
      options: idOptions(methods.data ?? [], (method) => method.name),
      selected: methodIds,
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

  return (
    <div className="page-stack">
      <PageHeader
        title={t('suppliers.approved.title')}
        actions={
          core ? (
            <Button data-variant="solid" onClick={() => setDialog({ kind: 'new' })}>
              {t('suppliers.approved.create')}
            </Button>
          ) : undefined
        }
      />
      <FilterBar
        columns={columns}
        onChange={filters.onChange}
        onClear={filters.onClear}
        onClearAll={() => list.clearFilters(['product_id', 'supplier_id', 'shipping_method_id', 'is_active'])}
      />
      {core && products.status === 'error' ? <ErrorAlert error={products.error} /> : null}
      {core && suppliers.status === 'error' ? <ErrorAlert error={suppliers.error} /> : null}
      {core && methods.status === 'error' ? <ErrorAlert error={methods.error} /> : null}
      {dialog === null && saves.steps.length > 0 ? <ThinkingSteps steps={saves.steps} /> : null}
      <ThinkingGate
        query={listed}
        loading={t('suppliers.approved.loading')}
        plan={listed.status === 'ready' && listed.data !== null ? approvedSupplierListSteps(listed.data) : null}
      >
        {(list) =>
          list.length === 0 ? (
            <EmptyState title={t('suppliers.approved.empty')} detail={t('suppliers.approved.emptyDetail')} />
          ) : (
            <DataTable caption={t('suppliers.approved.caption')}>
              <thead>
                <tr>
                  <th scope="col">{t('suppliers.approved.sku')}</th>
                  <th scope="col">{t('suppliers.approved.supplier')}</th>
                  <th scope="col">{t('suppliers.approved.unitPrice')}</th>
                  <th scope="col">{t('suppliers.approved.leadTime')}</th>
                  <th scope="col">{t('suppliers.approved.shippingMethod')}</th>
                  <th scope="col">{t('suppliers.approved.moq')}</th>
                  <th scope="col">{t('common.active')}</th>
                  {core ? (
                    <th scope="col">
                      <span className="sr-only">{t('common.actions')}</span>
                    </th>
                  ) : null}
                </tr>
              </thead>
              <tbody>
                {list.map((row) => (
                  <tr key={row.id}>
                    <td><ProductLink productId={row.product_id}>{row.product_sku}</ProductLink></td>
                    <td>{row.supplier_name}</td>
                    <td>
                      <Money value={row.unit_price} />
                    </td>
                    <td>{fmt.quantity(row.lead_time_days)}</td>
                    <td>{row.shipping_method_name ?? '—'}</td>
                    <td>{fmt.quantity(row.min_order_qty)}</td>
                    <td>
                      <ActiveBadge active={row.is_active} />
                    </td>
                    {core ? (
                      <td className="row-actions">
                        <Button onClick={() => setDialog({ kind: 'edit', row })}>{t('common.edit')}</Button>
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
        ready={rows.status === 'ready' && rows.data !== null}
        page={list.page}
        size={list.size}
        total={rows.data?.total ?? 0}
        onPage={list.setPage}
        onSize={list.setSize}
      />
      {dialog ? (
        <ApprovedSupplierDialog
          key={dialog.kind === 'new' ? 'new' : dialog.row.id}
          mode={dialog}
          products={products.data ?? []}
          suppliers={suppliers.data ?? []}
          methods={methods.data ?? []}
          run={saves.run}
          steps={saves.steps}
          onOpenChange={(open) => {
            if (!open) setDialog(null)
          }}
          onSaved={() => {
            setDialog(null)
            rows.reload()
          }}
        />
      ) : null}
    </div>
  )
}

function methodLabel(method: ShippingMethod): string {
  return translate('suppliers.approved.methodWindow', {
    name: method.name,
    min: method.transit_days_min,
    max: method.transit_days_max,
  })
}

function ApprovedSupplierDialog({
  mode,
  products,
  suppliers,
  methods,
  run,
  steps,
  onOpenChange,
  onSaved,
}: {
  mode: DialogMode
  products: Product[]
  suppliers: Supplier[]
  methods: ShippingMethod[]
  run: ReturnType<typeof useThinking>['run']
  steps: ReturnType<typeof useThinking>['steps']
  onOpenChange: (open: boolean) => void
  onSaved: () => void
}) {
  const existing = mode.kind === 'edit' ? mode.row : null
  const [productId, setProductId] = useState<string | null>(existing ? String(existing.product_id) : null)
  const [supplierId, setSupplierId] = useState<string | null>(existing ? String(existing.supplier_id) : null)
  const [unitPrice, setUnitPrice] = useState(existing?.unit_price ?? '')
  const [leadTime, setLeadTime] = useState<number | null>(existing?.lead_time_days ?? null)
  const [minOrderQty, setMinOrderQty] = useState<number | null>(existing?.min_order_qty ?? null)
  const [shippingMethodId, setShippingMethodId] = useState<string | null>(
    existing?.shipping_method_id == null ? null : String(existing.shipping_method_id),
  )
  const [active, setActive] = useState(existing?.is_active ?? true)
  const [error, setError] = useState<ErrorResponse | null>(null)
  const [saving, setSaving] = useState(false)
  const { t } = useI18n()
  const activeProducts = products.filter((product) => product.is_active || product.id === existing?.product_id)
  const activeSuppliers = suppliers.filter((supplier) => supplier.is_active || supplier.id === existing?.supplier_id)
  const methodChoices = methods.filter((method) => method.is_active || method.id === existing?.shipping_method_id)

  async function save() {
    const price = normalizeMoney(unitPrice)
    if (existing === null && (productId === null || supplierId === null)) {
      setError({ code: 'validation', message: t('suppliers.approved.chooseBoth') })
      return
    }
    if (price === null) {
      setError({ code: 'validation', message: t('suppliers.approved.unitPriceInvalid') })
      return
    }
    if (leadTime === null || !Number.isInteger(leadTime) || leadTime < 0) {
      setError({ code: 'validation', message: t('suppliers.approved.leadTimeInvalid') })
      return
    }
    if (minOrderQty === null || !Number.isInteger(minOrderQty) || minOrderQty < 1) {
      setError({ code: 'validation', message: t('suppliers.approved.minOrderInvalid') })
      return
    }
    const productName = existing?.product_name ?? products.find((product) => String(product.id) === productId)?.name ?? ''
    const supplierName = existing?.supplier_name ?? suppliers.find((supplier) => String(supplier.id) === supplierId)?.name ?? ''
    setSaving(true)
    const result = await run(
      approvedSupplierSaveSteps({
        productName,
        supplierName,
        unitPrice: price,
        leadTimeDays: leadTime,
        minOrderQty,
      }),
      () =>
        existing === null
          ? settle<ApprovedSupplier>(
              client.POST('/api/approved-suppliers', {
                body: {
                  product_id: Number(productId),
                  supplier_id: Number(supplierId),
                  unit_price: price,
                  lead_time_days: leadTime,
                  min_order_qty: minOrderQty,
                  ...(shippingMethodId === null ? {} : { shipping_method_id: Number(shippingMethodId) }),
                } satisfies ApprovedSupplierCreate,
              }),
            )
          : settle<ApprovedSupplier>(
              client.PATCH('/api/approved-suppliers/{approved_supplier_id}', {
                params: { path: { approved_supplier_id: existing.id } },
                body: {
                  unit_price: price,
                  lead_time_days: leadTime,
                  min_order_qty: minOrderQty,
                  shipping_method_id: shippingMethodId === null ? null : Number(shippingMethodId),
                  is_active: active,
                } satisfies ApprovedSupplierUpdate,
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
      title={existing === null ? t('suppliers.approved.create') : t('suppliers.approved.editTitle')}
      description={t('suppliers.approved.description')}
      error={error}
      saving={saving}
      submitLabel={existing === null ? t('suppliers.approved.save') : t('common.saveChanges')}
      onOpenChange={onOpenChange}
      onSubmit={() => {
        void save()
      }}
    >
      {steps.length > 0 ? <ThinkingSteps steps={steps} /> : null}
      {existing === null ? (
        <>
          <ChoiceField
            label={t('suppliers.approved.product')}
            value={productId}
            onValueChange={setProductId}
            options={activeProducts.map((product) => ({ value: String(product.id), label: t('common.codeName', { code: product.sku, name: product.name }) }))}
            placeholder={t('suppliers.approved.chooseProduct')}
          />
          <ChoiceField
            label={t('suppliers.approved.supplier')}
            value={supplierId}
            onValueChange={setSupplierId}
            options={activeSuppliers.map((supplier) => ({ value: String(supplier.id), label: t('common.codeName', { code: supplier.code, name: supplier.name }) }))}
            placeholder={t('suppliers.approved.chooseSupplier')}
          />
        </>
      ) : (
        <>
          <p>{existing.product_sku}</p>
          <p>{existing.supplier_name}</p>
        </>
      )}
      <TextField label={t('suppliers.approved.unitPrice')} value={unitPrice} onValueChange={setUnitPrice} />
      <IntegerField label={t('suppliers.dialog.leadTime')} value={leadTime} onValueChange={setLeadTime} min={0} />
      <IntegerField label={t('suppliers.approved.minOrder')} value={minOrderQty} onValueChange={setMinOrderQty} min={1} />
      <ChoiceField
        label={t('suppliers.approved.shippingMethod')}
        value={shippingMethodId ?? 'default'}
        onValueChange={(next) => setShippingMethodId(next === null || next === 'default' ? null : next)}
        options={[
          { value: 'default', label: t('suppliers.approved.defaultMethod') },
          ...methodChoices.map((method) => ({ value: String(method.id), label: methodLabel(method) })),
        ]}
      />
      {existing ? (
        <Field>
          <Switch checked={active} onCheckedChange={setActive} />
          <FieldLabel>{t('common.active')}</FieldLabel>
        </Field>
      ) : null}
    </FormDialog>
  )
}
