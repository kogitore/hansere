import { Button } from '@ui-sdk/react/button'
import { Field, FieldLabel } from '@ui-sdk/react/field'
import { Textarea } from '@ui-sdk/react/textarea'
import { useEffect, useState, type KeyboardEvent } from 'react'
import { Link, useNavigate } from 'react-router'
import {
  client,
  type ApprovedSupplier,
  type ErrorResponse,
  type Product,
  type PurchaseOrder,
  type PurchaseOrderCreate,
  type ShippingMethod,
  type Supplier,
  type Warehouse,
} from '../api/client.ts'
import { fetchAllPages } from '../api/pages.ts'
import { useApi } from '../components/apiQuery.ts'
import { ErrorAlert } from '../components/ErrorAlert.tsx'
import { settle } from '../components/errors.ts'
import { ChoiceField, IntegerField, ProductPicker, TextField } from '../components/fields.tsx'
import { blankToNull, centsToMoney, formatMoney, formatQuantity, moneyToCents, normalizeMoney } from '../components/format.ts'
import { LoadingState } from '../components/LoadingState.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import { useI18n } from '../i18n/I18nProvider.tsx'
import { t } from '../i18n/runtime.ts'
import {
  Reveal,
  ThinkingPlaceholder,
  ThinkingSteps,
  newPurchaseOrderSteps,
  thinkingEnabled,
  useStagedContent,
} from '../thinking/index.ts'

type DraftLine = {
  key: string
  productId: number | null
  quantity: number | null
  unitCost: string
  costEdited: boolean
  pricedSupplierId: string | null
}

type ApprovedLookup = { supplierId: string | null; rows: ApprovedSupplier[] }

let nextLineKey = 0

function createLine(): DraftLine {
  nextLineKey += 1
  return { key: `line-${nextLineKey}`, productId: null, quantity: null, unitCost: '', costEdited: false, pricedSupplierId: null }
}

function costForProduct(productId: number, rows: ApprovedSupplier[], products: Product[]): string {
  const match = rows.find((row) => row.product_id === productId && row.is_active)
  if (match) return match.unit_price
  return products.find((product) => product.id === productId)?.standard_cost ?? ''
}

function minimumOrderWarning(line: DraftLine, lookup: ApprovedLookup | null): string | null {
  if (lookup === null || line.productId === null || line.quantity === null) return null
  const match = lookup.rows.find((row) => row.product_id === line.productId && row.is_active)
  if (!match || line.quantity >= match.min_order_qty) return null
  return t('po.create.belowMinimum', { n: formatQuantity(match.min_order_qty) })
}

export function NewPurchaseOrderPage() {
  const { t: translate } = useI18n()
  const suppliers = useApi(
    (signal) => fetchAllPages((window, next) => client.GET('/api/suppliers', { params: { query: window }, signal: next }), signal),
    [],
  )
  const warehouses = useApi(
    (signal) => fetchAllPages((window, next) => client.GET('/api/warehouses', { params: { query: window }, signal: next }), signal),
    [],
  )
  const products = useApi(
    (signal) => fetchAllPages((window, next) => client.GET('/api/products', { params: { query: window }, signal: next }), signal),
    [],
  )
  const shippingMethods = useApi(
    (signal) => fetchAllPages((window, next) => client.GET('/api/shipping-methods', { params: { query: window }, signal: next }), signal),
    [],
  )
  const failed = [suppliers, warehouses, products, shippingMethods].find((query) => query.status === 'error')
  const supplierRows = suppliers.status === 'ready' ? suppliers.data : null
  const warehouseRows = warehouses.status === 'ready' ? warehouses.data : null
  const productRows = products.status === 'ready' ? products.data : null
  const methodRows = shippingMethods.status === 'ready' ? shippingMethods.data : null
  const pending =
    suppliers.status === 'loading' ||
    warehouses.status === 'loading' ||
    products.status === 'loading' ||
    shippingMethods.status === 'loading'
  const staged = useStagedContent(
    supplierRows !== null && warehouseRows !== null && productRows !== null && methodRows !== null
      ? newPurchaseOrderSteps({
          suppliers: supplierRows,
          warehouses: warehouseRows,
          products: productRows,
          shippingMethods: methodRows,
        })
      : null,
  )
  const hold = thinkingEnabled() && failed === undefined && (pending || staged.hold)
  const showForm = supplierRows !== null && warehouseRows !== null && productRows !== null && methodRows !== null && !hold

  return (
    <div className="page-stack">
      <PageHeader title={translate('po.create.title')} />
      {staged.steps.length > 0 ? <ThinkingSteps steps={staged.steps} /> : null}
      {failed ? <ErrorAlert error={failed.error} /> : null}
      {!failed && !showForm ? (
        <>
          <LoadingState label={translate('po.create.loading')} />
          <ThinkingPlaceholder />
        </>
      ) : null}
      {showForm && supplierRows && warehouseRows && productRows && methodRows ? (
        <Reveal mode="block">
          <NewPurchaseOrderForm
            suppliers={supplierRows}
            warehouses={warehouseRows}
            products={productRows}
            shippingMethods={methodRows}
          />
        </Reveal>
      ) : null}
    </div>
  )
}

function shippingOptionLabel(method: ShippingMethod): string {
  return t('po.create.methodOption', {
    name: method.name,
    min: formatQuantity(method.transit_days_min),
    max: formatQuantity(method.transit_days_max),
  })
}

function NewPurchaseOrderForm({
  suppliers,
  warehouses,
  products,
  shippingMethods,
}: {
  suppliers: Supplier[]
  warehouses: Warehouse[]
  products: Product[]
  shippingMethods: ShippingMethod[]
}) {
  const { t: translate, fmt } = useI18n()
  const navigate = useNavigate()
  const preferred = warehouses.find((warehouse) => warehouse.code === 'WH-TPE') ?? warehouses[0]
  const activeMethods = shippingMethods.filter((method) => method.is_active)
  const preferredMethod = activeMethods.find((method) => method.is_default) ?? activeMethods[0] ?? null
  const [supplierId, setSupplierId] = useState<string | null>(null)
  const [warehouseId, setWarehouseId] = useState<string | null>(preferred ? String(preferred.id) : null)
  const [shippingMethodId, setShippingMethodId] = useState<string | null>(preferredMethod === null ? null : String(preferredMethod.id))
  const [expectedDate, setExpectedDate] = useState('')
  const [notes, setNotes] = useState('')
  const [lines, setLines] = useState<DraftLine[]>(() => [createLine()])
  const [error, setError] = useState<ErrorResponse | null>(null)
  const [saving, setSaving] = useState(false)
  const approved = useApi(async (signal) => {
    if (supplierId === null) {
      const data: ApprovedLookup = { supplierId: null, rows: [] }
      return { data, response: new Response(null, { status: 200 }) }
    }
    const result = await fetchAllPages(
      (window, next) =>
        client.GET('/api/approved-suppliers', {
          params: { query: { supplier_id: [Number(supplierId)], ...window } },
          signal: next,
        }),
      signal,
    )
    if (result.response.ok && result.data !== undefined) {
      const data: ApprovedLookup = { supplierId, rows: result.data }
      return { data, response: result.response }
    }
    return { error: result.error, response: result.response }
  }, [supplierId])
  const lookup = approved.status === 'ready' && approved.data?.supplierId === supplierId ? approved.data : null
  const activeSuppliers = suppliers.filter((supplier) => supplier.is_active)
  const activeProducts = products.filter((product) => product.is_active)
  const totalCents = lines.reduce((sum, line) => {
    if (line.productId === null || line.quantity === null || line.quantity < 1) return sum
    const cents = moneyToCents(line.unitCost)
    if (cents === null) return sum
    return sum + line.quantity * cents
  }, 0)

  useEffect(() => {
    if (supplierId === null || lookup === null) return
    const rows = lookup.rows
    setLines((current) => {
      let changed = false
      const next = current.map((line) => {
        if (line.productId === null) return line
        if (line.costEdited && line.pricedSupplierId === supplierId) return line
        const unitCost = costForProduct(line.productId, rows, products)
        if (line.unitCost === unitCost && !line.costEdited && line.pricedSupplierId === supplierId) return line
        changed = true
        return { ...line, unitCost, costEdited: false, pricedSupplierId: supplierId }
      })
      return changed ? next : current
    })
  }, [supplierId, lookup, products])

  function keepEnterFromSubmitting(event: KeyboardEvent<HTMLFormElement>) {
    if (event.key !== 'Enter') return
    const target = event.target
    if (!(target instanceof HTMLElement)) return
    if (target.tagName === 'BUTTON' || target.tagName === 'TEXTAREA') return
    event.preventDefault()
  }

  function chooseProduct(key: string, value: string | null) {
    const product = activeProducts.find((item) => String(item.id) === value) ?? null
    const rows = lookup?.rows ?? []
    setLines((current) =>
      current.map((line) => {
        if (line.key !== key) return line
        if (product === null) {
          return { ...line, productId: null, unitCost: '', costEdited: false, pricedSupplierId: supplierId }
        }
        return {
          ...line,
          productId: product.id,
          unitCost: costForProduct(product.id, rows, products),
          costEdited: false,
          pricedSupplierId: supplierId,
        }
      }),
    )
  }

  function chooseSupplier(next: string | null) {
    setSupplierId(next)
    if (next === supplierId) return
    setLines((current) =>
      current.map((line) => {
        if (line.productId === null) return { ...line, costEdited: false, pricedSupplierId: next }
        return {
          ...line,
          unitCost: costForProduct(line.productId, [], products),
          costEdited: false,
          pricedSupplierId: next,
        }
      }),
    )
  }

  async function save() {
    if (supplierId === null) {
      setError({ code: 'validation', message: translate('po.create.supplierRequired') })
      return
    }
    if (warehouseId === null) {
      setError({ code: 'validation', message: translate('po.create.warehouseRequired') })
      return
    }
    if (shippingMethodId === null) {
      setError({ code: 'validation', message: translate('po.create.methodRequired') })
      return
    }
    const payload: PurchaseOrderCreate['lines'] = []
    for (const line of lines) {
      const blank = line.productId === null && (line.quantity === null || line.quantity === 0) && line.unitCost.trim() === ''
      if (blank) continue
      const cost = normalizeMoney(line.unitCost)
      if (line.productId === null || line.quantity === null || !Number.isInteger(line.quantity) || line.quantity < 1 || cost === null) {
        setError({ code: 'validation', message: translate('po.create.lineInvalid') })
        return
      }
      payload.push({ product_id: line.productId, quantity_ordered: line.quantity, unit_cost: cost })
    }
    if (payload.length === 0) {
      setError({ code: 'validation', message: translate('po.create.lineRequired') })
      return
    }
    const body: PurchaseOrderCreate = {
      supplier_id: Number(supplierId),
      warehouse_id: Number(warehouseId),
      shipping_method_id: Number(shippingMethodId),
      lines: payload,
    }
    const expected = blankToNull(expectedDate)
    const note = blankToNull(notes)
    if (expected !== null) body.need_by_date = expected
    if (note !== null) body.notes = note
    setSaving(true)
    const result = await settle<PurchaseOrder>(client.POST('/api/purchase-orders', { body }))
    setSaving(false)
    if ('error' in result) {
      setError(result.error)
      return
    }
    navigate(`/purchase-orders/${result.data.id}`)
  }

  return (
    <form
      className="page-stack"
      noValidate
      onKeyDown={keepEnterFromSubmitting}
      onSubmit={(event) => {
        event.preventDefault()
        void save()
      }}
    >
      <div className="form-grid form-grid-2">
        <ChoiceField
          label={translate('po.create.supplier')}
          value={supplierId}
          onValueChange={chooseSupplier}
          options={activeSuppliers.map((supplier) => ({ value: String(supplier.id), label: `${supplier.code} ${supplier.name}` }))}
          placeholder={translate('po.create.chooseSupplier')}
        />
        <ChoiceField
          label={translate('po.create.warehouse')}
          value={warehouseId}
          onValueChange={setWarehouseId}
          options={warehouses.map((warehouse) => ({ value: String(warehouse.id), label: `${warehouse.code} ${warehouse.name}` }))}
          placeholder={translate('po.create.chooseWarehouse')}
        />
        <ChoiceField
          label={translate('po.create.shippingMethod')}
          value={shippingMethodId}
          onValueChange={setShippingMethodId}
          options={activeMethods.map((method) => ({ value: String(method.id), label: shippingOptionLabel(method) }))}
          placeholder={translate('po.create.chooseShippingMethod')}
        />
        <TextField label={translate('po.create.needByDate')} type="date" value={expectedDate} onValueChange={setExpectedDate} />
        <Field>
          <FieldLabel>{translate('po.create.notes')}</FieldLabel>
          <Textarea value={notes} onValueChange={setNotes} />
        </Field>
      </div>
      {approved.status === 'error' ? <ErrorAlert error={approved.error} /> : null}
      <div className="line-list">
        {lines.map((line, index) => {
          const warning = minimumOrderWarning(line, lookup)
          const number = fmt.quantity(index + 1)
          return (
            <div className="line-card" key={line.key}>
              <div className="line-row">
                <ProductPicker
                  label={lines.length === 1 ? translate('po.create.product') : translate('po.create.productNumber', { number })}
                  products={activeProducts}
                  value={line.productId === null ? null : String(line.productId)}
                  onValueChange={(value) => chooseProduct(line.key, value)}
                />
                <IntegerField
                  label={lines.length === 1 ? translate('po.create.quantity') : translate('po.create.quantityNumber', { number })}
                  value={line.quantity}
                  min={1}
                  onValueChange={(quantity) =>
                    setLines((current) => current.map((item) => (item.key === line.key ? { ...item, quantity } : item)))
                  }
                />
                <TextField
                  label={lines.length === 1 ? translate('po.create.unitCost') : translate('po.create.unitCostNumber', { number })}
                  value={line.unitCost}
                  onValueChange={(unitCost) =>
                    setLines((current) =>
                      current.map((item) => (item.key === line.key ? { ...item, unitCost, costEdited: true } : item)),
                    )
                  }
                />
                <Button onClick={() => setLines((current) => current.filter((item) => item.key !== line.key))}>
                  {translate('po.create.remove')}
                </Button>
              </div>
              {warning ? <p className="line-warning">{warning}</p> : null}
              {line.productId !== null ? (
                <Link to={`/products/${line.productId}/compare`}>{translate('po.create.compare')}</Link>
              ) : null}
            </div>
          )
        })}
      </div>
      <div className="total-bar">
        <Button onClick={() => setLines((current) => [...current, createLine()])}>{translate('po.create.addLine')}</Button>
        <p>
          {translate('po.create.total')} <strong>{formatMoney(centsToMoney(totalCents))}</strong>
        </p>
        <Button data-variant="solid" type="submit" disabled={saving}>
          {saving ? translate('po.create.saving') : translate('po.create.save')}
        </Button>
      </div>
      <ErrorAlert error={error} />
    </form>
  )
}
