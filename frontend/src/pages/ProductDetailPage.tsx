import { Button } from '@ui-sdk/react/button'
import { Field, FieldLabel } from '@ui-sdk/react/field'
import { useState } from 'react'
import { Link, useParams } from 'react-router'
import {
  client,
  type ApprovedSupplier,
  type InventoryItem,
  type InventoryMovement,
  type LeadTime,
  type Nonconformance,
  type Supplier,
  type components,
} from '../api/client.ts'
import { fetchAllPages } from '../api/pages.ts'
import { AppSwitch } from '../components/AppSwitch.tsx'
import { useApi } from '../components/apiQuery.ts'
import { ActiveBadge, BelowReorderBadge, MovementBadge, StatusBadge } from '../components/badges.tsx'
import { DataTable } from '../components/DataTable.tsx'
import { EmptyState } from '../components/EmptyState.tsx'
import { formatDateTime, formatQuantity, formatSignedQuantity, textOrDash } from '../components/format.ts'
import type { PageSize } from '../components/listQuery.ts'
import { Money } from '../components/Money.tsx'
import { ListPager } from '../components/Pagination.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import { QueryGate } from '../components/QueryGate.tsx'
import { useI18n } from '../i18n/I18nProvider.tsx'
import { ProductDialog } from './ProductsPage.tsx'

type ProductLine = components['schemas']['ProductPurchaseOrderLine']

type PageOf<T> = { items: T[]; total: number; limit: number; offset: number }

function windowFor(page: number, size: PageSize) {
  return { limit: size, offset: (page - 1) * size }
}

export function ProductDetailPage() {
  const { t } = useI18n()
  const params = useParams()
  const parsed = Number(params.id)
  const productId = Number.isInteger(parsed) && parsed > 0 ? parsed : 0
  const [editing, setEditing] = useState(false)
  const [openOnly, setOpenOnly] = useState(true)
  const [poPage, setPoPage] = useState(1)
  const [poSize, setPoSize] = useState<PageSize>(20)
  const [movePage, setMovePage] = useState(1)
  const [moveSize, setMoveSize] = useState<PageSize>(20)
  const [approvedPage, setApprovedPage] = useState(1)
  const [approvedSize, setApprovedSize] = useState<PageSize>(20)
  const [ncrPage, setNcrPage] = useState(1)
  const [ncrSize, setNcrSize] = useState<PageSize>(20)
  const product = useApi(
    (signal) => client.GET('/api/products/{product_id}', { params: { path: { product_id: productId } }, signal }),
    [productId],
  )
  const stock = useApi(
    (signal) =>
      fetchAllPages(
        (window, next) =>
          client.GET('/api/inventory', {
            params: { query: { product_id: [productId], ...window } },
            signal: next,
          }),
        signal,
      ),
    [productId],
  )
  const lines = useApi(
    (signal) =>
      client.GET('/api/products/{product_id}/purchase-order-lines', {
        params: {
          path: { product_id: productId },
          query: { open_only: openOnly, ...windowFor(poPage, poSize) },
        },
        signal,
      }),
    [productId, openOnly, poPage, poSize],
  )
  const movements = useApi(
    (signal) =>
      client.GET('/api/inventory/movements', {
        params: { query: { product_id: [productId], ...windowFor(movePage, moveSize) } },
        signal,
      }),
    [productId, movePage, moveSize],
  )
  const approved = useApi(
    (signal) =>
      client.GET('/api/approved-suppliers', {
        params: { query: { product_id: [productId], ...windowFor(approvedPage, approvedSize) } },
        signal,
      }),
    [productId, approvedPage, approvedSize],
  )
  const leadTimes = useApi(
    (signal) => client.GET('/api/lead-times', { params: { query: { product_id: productId } }, signal }),
    [productId],
  )
  const nonconformances = useApi(
    (signal) =>
      client.GET('/api/nonconformances', {
        params: { query: { product_id: [productId], ...windowFor(ncrPage, ncrSize) } },
        signal,
      }),
    [productId, ncrPage, ncrSize],
  )
  const suppliers = useApi(
    (signal) => {
      if (!editing) return Promise.resolve({ data: [] as Supplier[], response: new Response(null, { status: 200 }) })
      return fetchAllPages(
        (window, next) =>
          client.GET('/api/suppliers', { params: { query: { include_inactive: true, ...window } }, signal: next }),
        signal,
      )
    },
    [editing],
  )

  return (
    <div className="page-stack">
      <QueryGate query={product} loading={t('products.detail.loading')}>
        {(item) => (
          <>
            <PageHeader
              title={item.name}
              actions={
                <>
                  <Button render={<Link to={`/products/${item.id}/compare`} />}>{t('products.detail.compare')}</Button>
                  <Button data-variant="solid" onClick={() => setEditing(true)}>
                    {t('common.edit')}
                  </Button>
                </>
              }
            />
            <dl className="meta-grid">
              <div>
                <dt>{t('products.list.sku')}</dt>
                <dd>{item.sku}</dd>
              </div>
              <div>
                <dt>{t('products.dialog.uom')}</dt>
                <dd>{item.uom}</dd>
              </div>
              <div>
                <dt>{t('products.list.standardCost')}</dt>
                <dd>
                  <Money value={item.standard_cost} />
                </dd>
              </div>
              <div>
                <dt>{t('products.list.reorderPoint')}</dt>
                <dd>{formatQuantity(item.reorder_point)}</dd>
              </div>
              <div>
                <dt>{t('products.list.defaultSupplier')}</dt>
                <dd>{textOrDash(item.default_supplier_name)}</dd>
              </div>
              <div>
                <dt>{t('common.status')}</dt>
                <dd>
                  <ActiveBadge active={item.is_active} />
                </dd>
              </div>
            </dl>
            {editing ? (
              <ProductDialog
                mode={{ kind: 'edit', product: item }}
                suppliers={suppliers.data ?? []}
                onOpenChange={(open) => {
                  if (!open) setEditing(false)
                }}
                onSaved={() => {
                  setEditing(false)
                  product.reload()
                }}
              />
            ) : null}
          </>
        )}
      </QueryGate>
      <section className="page-section">
        <h2>{t('products.detail.stock')}</h2>
        <QueryGate query={stock} loading={t('products.detail.stockLoading')}>
          {(rows: InventoryItem[]) => {
            const allZero = rows.every((row) => row.quantity_on_hand === 0 && row.quantity_on_order === 0)
            if (allZero) return <EmptyState title={t('products.detail.stockEmpty')} />
            const onHand = rows.reduce((sum, row) => sum + row.quantity_on_hand, 0)
            const onOrder = rows.reduce((sum, row) => sum + row.quantity_on_order, 0)
            return (
              <DataTable caption={t('products.detail.stock')}>
                <thead>
                  <tr>
                    <th scope="col">{t('inventory.columnWarehouse')}</th>
                    <th scope="col">{t('inventory.columnOnHand')}</th>
                    <th scope="col">{t('inventory.columnOnOrder')}</th>
                    <th scope="col">{t('products.list.reorderPoint')}</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((row) => (
                    <tr key={`${row.product_id}-${row.warehouse_id}`}>
                      <td>{row.warehouse_code}</td>
                      <td>{formatQuantity(row.quantity_on_hand)}</td>
                      <td>{formatQuantity(row.quantity_on_order)}</td>
                      <td>
                        <BelowReorderBadge below={row.below_reorder} />
                      </td>
                    </tr>
                  ))}
                </tbody>
                <tfoot>
                  <tr>
                    <th scope="row">{t('products.detail.total')}</th>
                    <td>{formatQuantity(onHand)}</td>
                    <td>{formatQuantity(onOrder)}</td>
                    <td />
                  </tr>
                </tfoot>
              </DataTable>
            )
          }}
        </QueryGate>
      </section>
      <section className="page-section">
        <h2>{t('products.detail.orders')}</h2>
        <Field>
          <AppSwitch
            checked={openOnly}
            onCheckedChange={(value) => {
              setOpenOnly(value)
              setPoPage(1)
            }}
          />
          <FieldLabel>{t('products.detail.openOnly')}</FieldLabel>
        </Field>
        <QueryGate query={lines} loading={t('products.detail.ordersLoading')}>
          {(page: PageOf<ProductLine>) =>
            page.items.length === 0 ? (
              <EmptyState title={t('products.detail.ordersEmpty')} />
            ) : (
              <>
                <DataTable caption={t('products.detail.orders')}>
                  <thead>
                    <tr>
                      <th scope="col">{t('po.list.columnNumber')}</th>
                      <th scope="col">{t('po.list.columnStatus')}</th>
                      <th scope="col">{t('po.list.columnSupplier')}</th>
                      <th scope="col">{t('inventory.columnWarehouse')}</th>
                      <th scope="col">{t('po.detail.columnOrdered')}</th>
                      <th scope="col">{t('po.detail.columnReceived')}</th>
                      <th scope="col">{t('po.detail.columnRemaining')}</th>
                      <th scope="col">{t('po.detail.columnUnitCost')}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {page.items.map((line) => (
                      <tr key={line.line_id}>
                        <td>
                          <Link to={`/purchase-orders/${line.purchase_order_id}`}>{line.po_number}</Link>
                        </td>
                        <td>
                          <StatusBadge status={line.status} />
                        </td>
                        <td>{line.supplier_name}</td>
                        <td>{line.warehouse_code}</td>
                        <td>{formatQuantity(line.quantity_ordered)}</td>
                        <td>{formatQuantity(line.quantity_received)}</td>
                        <td>{formatQuantity(line.quantity_remaining)}</td>
                        <td>
                          <Money value={line.unit_cost} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </DataTable>
                <ListPager
                  ready
                  controlId="product-orders"
                  page={poPage}
                  size={poSize}
                  total={page.total}
                  onPage={setPoPage}
                  onSize={(size) => {
                    setPoSize(size)
                    setPoPage(1)
                  }}
                />
              </>
            )
          }
        </QueryGate>
      </section>
      <section className="page-section">
        <h2>{t('products.detail.movements')}</h2>
        <QueryGate query={movements} loading={t('products.detail.movementsLoading')}>
          {(page: PageOf<InventoryMovement>) =>
            page.items.length === 0 ? (
              <EmptyState title={t('products.detail.movementsEmpty')} />
            ) : (
              <>
                <DataTable caption={t('inventory.transactionsCaption')}>
                  <thead>
                    <tr>
                      <th scope="col">{t('inventory.columnTime')}</th>
                      <th scope="col">{t('inventory.columnWarehouse')}</th>
                      <th scope="col">{t('inventory.columnType')}</th>
                      <th scope="col">{t('inventory.columnQtyChange')}</th>
                      <th scope="col">{t('po.list.columnNumber')}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {page.items.map((movement) => (
                      <tr key={movement.id}>
                        <td>{formatDateTime(movement.created_at)}</td>
                        <td>{movement.warehouse_code}</td>
                        <td>
                          <MovementBadge type={movement.movement_type} />
                        </td>
                        <td>{formatSignedQuantity(movement.quantity)}</td>
                        <td>{textOrDash(movement.po_number)}</td>
                      </tr>
                    ))}
                  </tbody>
                </DataTable>
                <ListPager
                  ready
                  controlId="product-movements"
                  page={movePage}
                  size={moveSize}
                  total={page.total}
                  onPage={setMovePage}
                  onSize={(size) => {
                    setMoveSize(size)
                    setMovePage(1)
                  }}
                />
              </>
            )
          }
        </QueryGate>
      </section>
      <section className="page-section">
        <h2>{t('products.detail.suppliers')}</h2>
        <QueryGate query={approved} loading={t('products.detail.approvedLoading')}>
          {(page: PageOf<ApprovedSupplier>) =>
            page.items.length === 0 ? (
              <EmptyState title={t('products.detail.approvedEmpty')} />
            ) : (
              <>
                <DataTable caption={t('suppliers.approved.caption')}>
                  <thead>
                    <tr>
                      <th scope="col">{t('suppliers.approved.supplier')}</th>
                      <th scope="col">{t('suppliers.approved.unitPrice')}</th>
                      <th scope="col">{t('suppliers.approved.leadTime')}</th>
                      <th scope="col">{t('suppliers.approved.moq')}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {page.items.map((row) => (
                      <tr key={row.id}>
                        <td>{row.supplier_name}</td>
                        <td>
                          <Money value={row.unit_price} />
                        </td>
                        <td>{formatQuantity(row.lead_time_days)}</td>
                        <td>{formatQuantity(row.min_order_qty)}</td>
                      </tr>
                    ))}
                  </tbody>
                </DataTable>
                <ListPager
                  ready
                  controlId="product-approved"
                  page={approvedPage}
                  size={approvedSize}
                  total={page.total}
                  onPage={setApprovedPage}
                  onSize={(size) => {
                    setApprovedSize(size)
                    setApprovedPage(1)
                  }}
                />
              </>
            )
          }
        </QueryGate>
        <QueryGate query={leadTimes} loading={t('products.detail.leadLoading')}>
          {(rows: LeadTime[]) =>
            rows.length === 0 ? (
              <EmptyState title={t('products.detail.leadEmpty')} />
            ) : (
              <DataTable caption={t('leadTimes.caption')}>
                <thead>
                  <tr>
                    <th scope="col">{t('suppliers.approved.supplier')}</th>
                    <th scope="col">{t('suppliers.approved.shippingMethod')}</th>
                    <th scope="col">{t('leadTimes.days')}</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((row) => (
                    <tr key={row.id}>
                      <td>{row.supplier_name}</td>
                      <td>{textOrDash(row.shipping_method_name)}</td>
                      <td>{formatQuantity(row.lead_time_days)}</td>
                    </tr>
                  ))}
                </tbody>
              </DataTable>
            )
          }
        </QueryGate>
      </section>
      <section className="page-section">
        <h2>{t('quality.list.title')}</h2>
        <QueryGate query={nonconformances} loading={t('products.detail.ncrLoading')}>
          {(page: PageOf<Nonconformance>) =>
            page.items.length === 0 ? (
              <EmptyState title={t('products.detail.ncrEmpty')} />
            ) : (
              <>
                <DataTable caption={t('quality.list.caption')}>
                  <thead>
                    <tr>
                      <th scope="col">{t('quality.list.columnNumber')}</th>
                      <th scope="col">{t('quality.list.columnSupplier')}</th>
                      <th scope="col">{t('quality.list.columnQuantity')}</th>
                      <th scope="col">{t('quality.list.columnReason')}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {page.items.map((row) => (
                      <tr key={row.id}>
                        <td>{row.ncr_number}</td>
                        <td>{row.supplier_name}</td>
                        <td>{formatQuantity(row.quantity)}</td>
                        <td>{row.reason}</td>
                      </tr>
                    ))}
                  </tbody>
                </DataTable>
                <ListPager
                  ready
                  controlId="product-ncr"
                  page={ncrPage}
                  size={ncrSize}
                  total={page.total}
                  onPage={setNcrPage}
                  onSize={(size) => {
                    setNcrSize(size)
                    setNcrPage(1)
                  }}
                />
              </>
            )
          }
        </QueryGate>
      </section>
    </div>
  )
}
