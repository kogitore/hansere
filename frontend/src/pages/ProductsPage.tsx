import { Button } from '@ui-sdk/react/button'
import { Field, FieldLabel } from '@ui-sdk/react/field'
import { AppSwitch } from '../components/AppSwitch.tsx'
import { Textarea } from '@ui-sdk/react/textarea'
import { useState } from 'react'
import { Link } from 'react-router'
import { ProductLink } from '../components/ProductLink.tsx'
import { client, type ErrorResponse, type Product, type ProductCreate, type ProductUpdate, type Supplier } from '../api/client.ts'
import { fetchAllPages } from '../api/pages.ts'
import { useApi } from '../components/apiQuery.ts'
import { ActiveBadge } from '../components/badges.tsx'
import { DataTable } from '../components/DataTable.tsx'
import { EmptyState } from '../components/EmptyState.tsx'
import { settle } from '../components/errors.ts'
import { FilterBar } from '../components/FilterBar.tsx'
import { ChoiceField, IntegerField, TextField } from '../components/fields.tsx'
import { blankToNull, normalizeMoney, textOrDash } from '../components/format.ts'
import { FormDialog } from '../components/FormDialog.tsx'
import { activeQuery, bindFilters, flagSelected, idOptions, itemState, numberParams, useListQuery } from '../components/listQuery.ts'
import { Money } from '../components/Money.tsx'
import { ListPager } from '../components/Pagination.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import { useI18n } from '../i18n/I18nProvider.tsx'
import { ThinkingGate, productListSteps } from '../thinking/index.ts'

export type DialogMode = { kind: 'new' } | { kind: 'edit'; product: Product }

export function ProductsPage() {
  const { t, fmt } = useI18n()
  const list = useListQuery()
  const [dialog, setDialog] = useState<DialogMode | null>(null)
  const query = list.text('q').trim()
  const isActive = list.tri('is_active')
  const supplierIds = list.many('supplier_id')
  const products = useApi(
    (signal) =>
      client.GET('/api/products', {
        params: {
          query: {
            q: query.length > 0 ? query : undefined,
            supplier_id: numberParams(supplierIds),
            ...activeQuery(list.flag('include_inactive'), isActive, false),
            limit: list.limit,
            offset: list.offset,
          },
        },
        signal,
      }),
    [query, supplierIds.join(','), list.flag('include_inactive'), isActive, list.limit, list.offset],
  )
  const suppliers = useApi(
    (signal) =>
      fetchAllPages(
        (window, next) =>
          client.GET('/api/suppliers', { params: { query: { include_inactive: true, ...window } }, signal: next }),
        signal,
      ),
    [],
  )
  const rows = itemState(products)
  const filters = bindFilters(list, ['is_active'])

  return (
    <div className="page-stack">
      <PageHeader
        title={t('products.list.title')}
        actions={
          <Button data-variant="solid" onClick={() => setDialog({ kind: 'new' })}>
            {t('products.list.new')}
          </Button>
        }
      />
      <div className="toolbar">
        <TextField label={t('products.list.search')} type="search" value={list.text('q')} onValueChange={(value) => list.setText('q', value)} />
        <Field>
          <AppSwitch checked={list.flag('include_inactive')} onCheckedChange={(value) => list.setFlag('include_inactive', value)} />
          <FieldLabel>{t('common.includeInactive')}</FieldLabel>
        </Field>
      </div>
      <FilterBar
        columns={[
          {
            id: 'supplier_id',
            label: t('products.list.defaultSupplier'),
            multiple: true,
            options: idOptions(suppliers.data ?? [], (supplier) => t('common.codeName', { code: supplier.code, name: supplier.name })),
            selected: supplierIds,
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
        ]}
        onChange={filters.onChange}
        onClear={filters.onClear}
        onClearAll={() => list.clearFilters(['supplier_id', 'is_active'])}
      />
      <ThinkingGate
        query={rows}
        loading={t('products.list.loading')}
        plan={rows.status === 'ready' && rows.data !== null ? productListSteps(rows.data) : null}
      >
        {(rows) =>
          rows.length === 0 ? (
            <EmptyState title={t('products.list.empty')} detail={t('products.list.emptyDetail')} />
          ) : (
            <DataTable caption={t('products.list.caption')}>
              <thead>
                <tr>
                  <th scope="col">{t('products.list.sku')}</th>
                  <th scope="col">{t('common.name')}</th>
                  <th scope="col">{t('products.list.uom')}</th>
                  <th scope="col">{t('products.list.standardCost')}</th>
                  <th scope="col">{t('products.list.reorderPoint')}</th>
                  <th scope="col">{t('products.list.defaultSupplier')}</th>
                  <th scope="col">{t('common.status')}</th>
                  <th scope="col">
                    <span className="sr-only">{t('common.actions')}</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {rows.map((product) => (
                  <tr key={product.id}>
                    <td><ProductLink productId={product.id}>{product.sku}</ProductLink></td>
                    <td>{product.name}</td>
                    <td>{product.uom}</td>
                    <td>
                      <Money value={product.standard_cost} />
                    </td>
                    <td>{fmt.quantity(product.reorder_point)}</td>
                    <td>{textOrDash(product.default_supplier_name)}</td>
                    <td>
                      <ActiveBadge active={product.is_active} />
                    </td>
                    <td className="row-actions">
                      <Button render={<Link to={`/products/${product.id}/compare`} />}>{t('products.list.compare')}</Button>
                      <Button onClick={() => setDialog({ kind: 'edit', product })}>{t('common.edit')}</Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </DataTable>
          )
        }
      </ThinkingGate>
      <ListPager
        ready={products.status === 'ready' && products.data !== null}
        page={list.page}
        size={list.size}
        total={products.data?.total ?? 0}
        onPage={list.setPage}
        onSize={list.setSize}
      />
      {dialog ? (
        <ProductDialog
          key={dialog.kind === 'new' ? 'new' : dialog.product.id}
          mode={dialog}
          suppliers={suppliers.data ?? []}
          onOpenChange={(open) => {
            if (!open) setDialog(null)
          }}
          onSaved={() => {
            setDialog(null)
            products.reload()
          }}
        />
      ) : null}
    </div>
  )
}

export function ProductDialog({
  mode,
  suppliers,
  onOpenChange,
  onSaved,
}: {
  mode: DialogMode
  suppliers: Supplier[]
  onOpenChange: (open: boolean) => void
  onSaved: () => void
}) {
  const existing = mode.kind === 'edit' ? mode.product : null
  const [sku, setSku] = useState(existing?.sku ?? '')
  const [name, setName] = useState(existing?.name ?? '')
  const [description, setDescription] = useState(existing?.description ?? '')
  const [uom, setUom] = useState(existing?.uom ?? 'EA')
  const [standardCost, setStandardCost] = useState(existing?.standard_cost ?? '0.00')
  const [reorderPoint, setReorderPoint] = useState<number | null>(existing?.reorder_point ?? 0)
  const [supplierId, setSupplierId] = useState(existing?.default_supplier_id === null || existing === null ? 'none' : String(existing.default_supplier_id))
  const [active, setActive] = useState(existing?.is_active ?? true)
  const [error, setError] = useState<ErrorResponse | null>(null)
  const [saving, setSaving] = useState(false)
  const { t } = useI18n()
  const options = [
    { value: 'none', label: t('common.none') },
    ...suppliers
      .filter((supplier) => supplier.is_active || supplier.id === existing?.default_supplier_id)
      .map((supplier) => ({ value: String(supplier.id), label: t('common.codeName', { code: supplier.code, name: supplier.name }) })),
  ]

  async function save() {
    const cost = normalizeMoney(standardCost)
    if (sku.trim().length === 0 || name.trim().length === 0 || uom.trim().length === 0) {
      setError({ code: 'validation', message: t('products.dialog.required') })
      return
    }
    if (cost === null) {
      setError({ code: 'validation', message: t('products.dialog.costInvalid') })
      return
    }
    if (reorderPoint === null || !Number.isInteger(reorderPoint) || reorderPoint < 0) {
      setError({ code: 'validation', message: t('products.dialog.reorderInvalid') })
      return
    }
    const supplier = supplierId === 'none' ? null : Number(supplierId)
    setSaving(true)
    const result =
      existing === null
        ? await settle<Product>(
            client.POST('/api/products', {
              body: {
                sku: sku.trim(),
                name: name.trim(),
                description: blankToNull(description),
                uom: uom.trim(),
                standard_cost: cost,
                reorder_point: reorderPoint,
                default_supplier_id: supplier,
              } satisfies ProductCreate,
            }),
          )
        : await settle<Product>(
            client.PATCH('/api/products/{product_id}', {
              params: { path: { product_id: existing.id } },
              body: {
                sku: sku.trim(),
                name: name.trim(),
                description: blankToNull(description),
                uom: uom.trim(),
                standard_cost: cost,
                reorder_point: reorderPoint,
                default_supplier_id: supplier,
                is_active: active,
              } satisfies ProductUpdate,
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
      title={existing === null ? t('products.dialog.createTitle') : t('products.dialog.editTitle')}
      description={t('products.dialog.unique')}
      error={error}
      saving={saving}
      submitLabel={existing === null ? t('products.dialog.create') : t('common.saveChanges')}
      onOpenChange={onOpenChange}
      onSubmit={() => {
        void save()
      }}
    >
      <TextField label={t('products.list.sku')} value={sku} onValueChange={setSku} autoComplete="off" />
      <TextField label={t('common.name')} value={name} onValueChange={setName} />
      <Field>
        <FieldLabel>{t('products.dialog.description')}</FieldLabel>
        <Textarea value={description} onValueChange={setDescription} />
      </Field>
      <TextField label={t('products.dialog.uom')} value={uom} onValueChange={setUom} />
      <TextField label={t('products.dialog.standardCost')} value={standardCost} onValueChange={setStandardCost} />
      <IntegerField label={t('products.dialog.reorderPoint')} value={reorderPoint} onValueChange={setReorderPoint} min={0} />
      <ChoiceField label={t('products.dialog.defaultSupplier')} value={supplierId} onValueChange={(next) => setSupplierId(next ?? 'none')} options={options} />
      {existing ? (
        <Field>
          <AppSwitch checked={active} onCheckedChange={setActive} />
          <FieldLabel>{t('common.active')}</FieldLabel>
        </Field>
      ) : null}
    </FormDialog>
  )
}
