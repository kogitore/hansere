import { Button } from '@ui-sdk/react/button'
import { useState } from 'react'
import { ProductLink } from '../components/ProductLink.tsx'
import {
  client,
  type ErrorResponse,
  type LeadTime,
  type LeadTimeUpsert,
  type Product,
  type ShippingMethod,
  type Supplier,
} from '../api/client.ts'
import { fetchAllPages } from '../api/pages.ts'
import { useCurrentUser } from '../app/AuthProvider.tsx'
import { useApi } from '../components/apiQuery.ts'
import { DataTable } from '../components/DataTable.tsx'
import { EmptyState } from '../components/EmptyState.tsx'
import { settle, toErrorResponse } from '../components/errors.ts'
import { ChoiceField, IntegerField } from '../components/fields.tsx'
import { FormDialog } from '../components/FormDialog.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import { useToaster } from '../components/ToastProvider.tsx'
import { useI18n } from '../i18n/I18nProvider.tsx'
import { ThinkingGate, ThinkingSteps, leadTimeListSteps, leadTimeSaveSteps, useThinking } from '../thinking/index.ts'

type DialogMode = { kind: 'new' } | { kind: 'edit'; row: LeadTime }

const anyValue = 'any'

function methodName(row: LeadTime, anyLabel: string): string {
  if (row.shipping_method_name === null || row.shipping_method_name.trim() === '') return anyLabel
  return row.shipping_method_name
}

export function LeadTimesPage() {
  const { t } = useI18n()
  const user = useCurrentUser()
  const toaster = useToaster()
  const core = user.role === 'core'
  const [dialog, setDialog] = useState<DialogMode | null>(null)
  const [pending, setPending] = useState<LeadTime | null>(null)
  const [deleteError, setDeleteError] = useState<ErrorResponse | null>(null)
  const [deleting, setDeleting] = useState(false)
  const rows = useApi((signal) => client.GET('/api/lead-times', { signal }), [])
  const suppliers = useApi((signal) => {
    if (!core) return Promise.resolve({ data: [] as Supplier[], response: new Response(null, { status: 200 }) })
    return fetchAllPages((window, next) => client.GET('/api/suppliers', { params: { query: window }, signal: next }), signal)
  }, [core])
  const products = useApi((signal) => {
    if (!core) return Promise.resolve({ data: [] as Product[], response: new Response(null, { status: 200 }) })
    return fetchAllPages((window, next) => client.GET('/api/products', { params: { query: window }, signal: next }), signal)
  }, [core])
  const methods = useApi((signal) => {
    if (!core) return Promise.resolve({ data: [] as ShippingMethod[], response: new Response(null, { status: 200 }) })
    return fetchAllPages((window, next) => client.GET('/api/shipping-methods', { params: { query: window }, signal: next }), signal)
  }, [core])
  const saves = useThinking()

  async function remove(row: LeadTime) {
    setDeleteError(null)
    setDeleting(true)
    try {
      const result = await client.DELETE('/api/lead-times/{lead_time_id}', {
        params: { path: { lead_time_id: row.id } },
      })
      if (!result.response.ok) {
        setDeleteError(toErrorResponse(result.error, result.response))
        setDeleting(false)
        return
      }
    } catch (reason) {
      setDeleteError(toErrorResponse(reason))
      setDeleting(false)
      return
    }
    setDeleting(false)
    setPending(null)
    toaster.success(t('leadTimes.deleted'))
    rows.reload()
  }

  return (
    <div className="page-stack">
      <PageHeader
        title={t('leadTimes.title')}
        actions={
          core ? (
            <Button data-variant="solid" onClick={() => setDialog({ kind: 'new' })}>
              {t('leadTimes.create')}
            </Button>
          ) : undefined
        }
      />
      <p className="muted">{t('leadTimes.intro')}</p>
      {dialog === null && saves.steps.length > 0 ? <ThinkingSteps steps={saves.steps} /> : null}
      <ThinkingGate
        query={rows}
        loading={t('leadTimes.loading')}
        plan={rows.status === 'ready' && rows.data !== null ? leadTimeListSteps(rows.data) : null}
      >
        {(items) =>
          items.length === 0 ? (
            <EmptyState title={t('leadTimes.empty')} />
          ) : (
            <DataTable caption={t('leadTimes.caption')}>
              <thead>
                <tr>
                  <th scope="col">{t('suppliers.approved.supplier')}</th>
                  <th scope="col">{t('suppliers.approved.product')}</th>
                  <th scope="col">{t('suppliers.approved.shippingMethod')}</th>
                  <th scope="col">{t('leadTimes.days')}</th>
                  {core ? (
                    <th scope="col">
                      <span className="sr-only">{t('common.actions')}</span>
                    </th>
                  ) : null}
                </tr>
              </thead>
              <tbody>
                {items.map((row) => {
                  const method = methodName(row, t('leadTimes.anyMethod'))
                  return (
                    <tr key={row.id}>
                      <td>{row.supplier_name}</td>
                      <td>
                        <ProductLink productId={row.product_id}>{row.product_sku}</ProductLink> {row.product_name}
                      </td>
                      <td>{method}</td>
                      <td>{row.lead_time_days}</td>
                      {core ? (
                        <td className="row-actions">
                          <Button
                            aria-label={t('leadTimes.edit', { supplier: row.supplier_name, sku: row.product_sku, method })}
                            onClick={() => setDialog({ kind: 'edit', row })}
                          >
                            {t('common.edit')}
                          </Button>
                          <Button
                            aria-label={t('leadTimes.delete', { supplier: row.supplier_name, sku: row.product_sku, method })}
                            onClick={() => {
                              setDeleteError(null)
                              setPending(row)
                            }}
                          >
                            {t('common.delete')}
                          </Button>
                        </td>
                      ) : null}
                    </tr>
                  )
                })}
              </tbody>
            </DataTable>
          )
        }
      </ThinkingGate>
      {dialog ? (
        <LeadTimeDialog
          key={dialog.kind === 'new' ? 'new' : dialog.row.id}
          mode={dialog}
          suppliers={suppliers.data ?? []}
          products={products.data ?? []}
          methods={methods.data ?? []}
          catalogError={suppliers.status === 'error' ? suppliers.error : products.status === 'error' ? products.error : methods.status === 'error' ? methods.error : null}
          run={saves.run}
          steps={saves.steps}
          onOpenChange={(open) => {
            if (!open) setDialog(null)
          }}
          onSaved={() => {
            setDialog(null)
            toaster.success(t('leadTimes.saved'))
            rows.reload()
          }}
        />
      ) : null}
      {pending ? (
        <FormDialog
          open
          title={t('leadTimes.deleteTitle')}
          description={t('leadTimes.deleteDescription', { supplier: pending.supplier_name, product: pending.product_name })}
          error={deleteError}
          saving={deleting}
          submitLabel={t('leadTimes.deleteConfirm')}
          onOpenChange={(open) => {
            if (!open) setPending(null)
          }}
          onSubmit={() => {
            void remove(pending)
          }}
        >
          {null}
        </FormDialog>
      ) : null}
    </div>
  )
}

function LeadTimeDialog({
  mode,
  suppliers,
  products,
  methods,
  catalogError,
  run,
  steps,
  onOpenChange,
  onSaved,
}: {
  mode: DialogMode
  suppliers: Supplier[]
  products: Product[]
  methods: ShippingMethod[]
  catalogError: ErrorResponse | null
  run: ReturnType<typeof useThinking>['run']
  steps: ReturnType<typeof useThinking>['steps']
  onOpenChange: (open: boolean) => void
  onSaved: () => void
}) {
  const existing = mode.kind === 'edit' ? mode.row : null
  const { t } = useI18n()
  const [supplierId, setSupplierId] = useState<string | null>(existing ? String(existing.supplier_id) : null)
  const [productId, setProductId] = useState<string | null>(existing ? String(existing.product_id) : null)
  const [methodId, setMethodId] = useState(existing?.shipping_method_id == null ? anyValue : String(existing.shipping_method_id))
  const [days, setDays] = useState<number | null>(existing?.lead_time_days ?? null)
  const [error, setError] = useState<ErrorResponse | null>(null)
  const [saving, setSaving] = useState(false)
  const activeSuppliers = suppliers.filter((supplier) => supplier.is_active || supplier.id === existing?.supplier_id)
  const activeProducts = products.filter((product) => product.is_active || product.id === existing?.product_id)
  const activeMethods = methods.filter((method) => method.is_active || method.id === existing?.shipping_method_id)

  async function save() {
    if (supplierId === null || productId === null) {
      setError({ code: 'validation', message: t('suppliers.approved.chooseBoth') })
      return
    }
    if (days === null || !Number.isInteger(days) || days < 0) {
      setError({ code: 'validation', message: t('suppliers.approved.leadTimeInvalid') })
      return
    }
    const supplierName = suppliers.find((supplier) => String(supplier.id) === supplierId)?.name ?? existing?.supplier_name ?? ''
    const productName = products.find((product) => String(product.id) === productId)?.name ?? existing?.product_name ?? ''
    const body: LeadTimeUpsert = {
      supplier_id: Number(supplierId),
      product_id: Number(productId),
      shipping_method_id: methodId === anyValue ? null : Number(methodId),
      lead_time_days: days,
    }
    setSaving(true)
    const result = await run(leadTimeSaveSteps({ supplierName, productName, leadTimeDays: days }), () =>
      settle<LeadTime>(client.PUT('/api/lead-times', { body })),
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
      title={existing === null ? t('leadTimes.create') : t('leadTimes.editTitle')}
      description={t('leadTimes.description')}
      error={error ?? catalogError}
      saving={saving}
      submitLabel={existing === null ? t('common.save') : t('common.saveChanges')}
      onOpenChange={onOpenChange}
      onSubmit={() => {
        void save()
      }}
    >
      {steps.length > 0 ? <ThinkingSteps steps={steps} /> : null}
      <ChoiceField
        label={t('suppliers.approved.supplier')}
        value={supplierId}
        onValueChange={setSupplierId}
        options={activeSuppliers.map((supplier) => ({
          value: String(supplier.id),
          label: t('common.codeName', { code: supplier.code, name: supplier.name }),
        }))}
        placeholder={t('suppliers.approved.chooseSupplier')}
      />
      <ChoiceField
        label={t('suppliers.approved.product')}
        value={productId}
        onValueChange={setProductId}
        options={activeProducts.map((product) => ({
          value: String(product.id),
          label: t('common.codeName', { code: product.sku, name: product.name }),
        }))}
        placeholder={t('suppliers.approved.chooseProduct')}
      />
      <ChoiceField
        label={t('suppliers.approved.shippingMethod')}
        value={methodId}
        onValueChange={(next) => setMethodId(next ?? anyValue)}
        options={[
          { value: anyValue, label: t('leadTimes.anyMethod') },
          ...activeMethods.map((method) => ({ value: String(method.id), label: method.name })),
        ]}
      />
      <IntegerField label={t('leadTimes.days')} value={days} onValueChange={setDays} min={0} />
    </FormDialog>
  )
}
