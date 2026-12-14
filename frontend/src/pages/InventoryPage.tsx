import { Tabs, TabsList, TabsPanel, TabsTab } from '@ui-sdk/react/tabs'
import { useState } from 'react'
import { client, type InventoryMovement, type MovementType } from '../api/client.ts'
import { fetchAllPages } from '../api/pages.ts'
import { useApi } from '../components/apiQuery.ts'
import { BelowReorderBadge, MovementBadge } from '../components/badges.tsx'
import { DataTable } from '../components/DataTable.tsx'
import { EmptyState } from '../components/EmptyState.tsx'
import { FilterBar, type FilterColumn } from '../components/FilterBar.tsx'
import { TextField } from '../components/fields.tsx'
import { formatDateTime, formatQuantity, formatSignedQuantity, textOrDash } from '../components/format.ts'
import { bindFilters, flagSelected, idOptions, itemState, labelledOptions, numberParams, picked, useListQuery } from '../components/listQuery.ts'
import { ListPager } from '../components/Pagination.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import { ProductLink } from '../components/ProductLink.tsx'
import type { MessageKey } from '../i18n/catalog.ts'
import { useI18n } from '../i18n/I18nProvider.tsx'
import { ThinkingGate, inventoryMovementSteps, inventoryStockSteps } from '../thinking/index.ts'

const movementTypes = ['opening', 'receipt', 'adjustment', 'receipt_correction'] as const satisfies readonly MovementType[]

const movementKey: Record<MovementType, MessageKey> = {
  opening: 'enums.movementType.opening',
  receipt: 'enums.movementType.receipt',
  adjustment: 'enums.movementType.adjustment',
  receipt_correction: 'enums.movementType.receipt_correction',
}

export function InventoryPage() {
  const { t } = useI18n()
  const [tab, setTab] = useState<'on-hand' | 'movements'>('on-hand')
  const stock = useListQuery('stock')
  const moves = useListQuery('move')
  const query = stock.text('q').trim()
  const below = stock.tri('below_reorder')
  const stockWarehouses = stock.many('warehouse_id')
  const stockProducts = stock.many('product_id')
  const moveWarehouses = moves.many('warehouse_id')
  const moveProducts = moves.many('product_id')
  const moveTypes = moves.many('movement_type')
  const warehouses = useApi(
    (signal) => fetchAllPages((window, next) => client.GET('/api/warehouses', { params: { query: window }, signal: next }), signal),
    [],
  )
  const products = useApi(
    (signal) => fetchAllPages((window, next) => client.GET('/api/products', { params: { query: window }, signal: next }), signal),
    [],
  )
  const inventory = useApi(
    (signal) =>
      client.GET('/api/inventory', {
        params: {
          query: {
            q: query.length > 0 ? query : undefined,
            below_reorder: below,
            warehouse_id: numberParams(stockWarehouses),
            product_id: numberParams(stockProducts),
            limit: stock.limit,
            offset: stock.offset,
          },
        },
        signal,
      }),
    [query, below, stockWarehouses.join(','), stockProducts.join(','), stock.limit, stock.offset],
  )
  const movements = useApi(
    (signal) =>
      client.GET('/api/inventory/movements', {
        params: {
          query: {
            warehouse_id: numberParams(moveWarehouses),
            product_id: numberParams(moveProducts),
            movement_type: picked(moveTypes, movementTypes),
            limit: moves.limit,
            offset: moves.offset,
          },
        },
        signal,
      }),
    [moveWarehouses.join(','), moveProducts.join(','), moveTypes.join(','), moves.limit, moves.offset],
  )
  const stockRows = itemState(inventory)
  const movementRows = itemState(movements)
  const stockFilters = bindFilters(stock, ['below_reorder'])
  const moveFilters = bindFilters(moves, [])
  const warehouseOptions = idOptions(warehouses.data ?? [], (item) => t('common.codeName', { code: item.code, name: item.name }))
  const productOptions = idOptions(products.data ?? [], (item) => t('common.codeName', { code: item.sku, name: item.name }))
  const stockColumns: FilterColumn[] = [
    { id: 'product_id', label: t('inventory.columnSku'), multiple: true, options: productOptions, selected: stockProducts },
    { id: 'warehouse_id', label: t('inventory.warehouse'), multiple: true, options: warehouseOptions, selected: stockWarehouses },
    {
      id: 'below_reorder',
      label: t('common.belowReorder'),
      multiple: false,
      options: [
        { value: 'true', label: t('common.yes') },
        { value: 'false', label: t('common.no') },
      ],
      selected: flagSelected(below),
    },
  ]
  const moveColumns: FilterColumn[] = [
    { id: 'movement_type', label: t('inventory.columnType'), multiple: true, options: labelledOptions(movementTypes, (value) => t(movementKey[value])), selected: moveTypes },
    { id: 'product_id', label: t('inventory.columnSku'), multiple: true, options: productOptions, selected: moveProducts },
    { id: 'warehouse_id', label: t('inventory.warehouse'), multiple: true, options: warehouseOptions, selected: moveWarehouses },
  ]

  return (
    <div className="page-stack">
      <PageHeader title={t('inventory.title')} />
      <Tabs
        value={tab}
        onValueChange={(next) => {
          if (next === 'on-hand' || next === 'movements') setTab(next)
        }}
      >
        <TabsList aria-label={t('inventory.views')}>
          <TabsTab value="on-hand">{t('inventory.onHandTab')}</TabsTab>
          <TabsTab value="movements">{t('inventory.transactionsTab')}</TabsTab>
        </TabsList>
        <TabsPanel value="on-hand">
          <div className="toolbar">
            <TextField label={t('inventory.search')} type="search" value={stock.text('q')} onValueChange={(value) => stock.setText('q', value)} />
          </div>
          <FilterBar
            idPrefix="stock-"
            columns={stockColumns}
            onChange={stockFilters.onChange}
            onClear={stockFilters.onClear}
            onClearAll={() => stock.clearFilters(['product_id', 'warehouse_id', 'below_reorder'])}
          />
          <ThinkingGate
            query={stockRows}
            loading={t('inventory.loading')}
            plan={
              stockRows.status === 'ready' && stockRows.data !== null
                ? inventoryStockSteps({ rows: stockRows.data, warehouses: warehouses.data ?? [] })
                : null
            }
          >
            {(list) =>
              list.length === 0 ? (
                <EmptyState title={t('inventory.emptyTitle')} detail={t('inventory.emptyDetail')} />
              ) : (
                <DataTable caption={t('inventory.onHandCaption')}>
                  <thead>
                    <tr>
                      <th scope="col">{t('inventory.columnSku')}</th>
                      <th scope="col">{t('inventory.columnName')}</th>
                      <th scope="col">{t('inventory.columnWarehouse')}</th>
                      <th scope="col">{t('inventory.columnOnHand')}</th>
                      <th scope="col">{t('inventory.columnOnOrder')}</th>
                      <th scope="col">{t('inventory.columnReorderPoint')}</th>
                      <th scope="col">{t('inventory.columnStatus')}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {list.map((row) => (
                      <tr key={`${row.product_id}-${row.warehouse_id}`}>
                        <td><ProductLink productId={row.product_id}>{row.sku}</ProductLink></td>
                        <td><ProductLink productId={row.product_id}>{row.product_name}</ProductLink></td>
                        <td>{row.warehouse_code}</td>
                        <td>{formatQuantity(row.quantity_on_hand)}</td>
                        <td>{formatQuantity(row.quantity_on_order)}</td>
                        <td>{formatQuantity(row.reorder_point)}</td>
                        <td>
                          <BelowReorderBadge below={row.below_reorder} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </DataTable>
              )
            }
          </ThinkingGate>
          <ListPager
            controlId="stock-page-size"
            ready={inventory.status === 'ready' && inventory.data !== null}
            page={stock.page}
            size={stock.size}
            total={inventory.data?.total ?? 0}
            onPage={stock.setPage}
            onSize={stock.setSize}
          />
        </TabsPanel>
        <TabsPanel value="movements">
          {tab === 'movements' ? (
            <>
              <FilterBar
                idPrefix="move-"
                columns={moveColumns}
                onChange={moveFilters.onChange}
                onClear={moveFilters.onClear}
                onClearAll={() => moves.clearFilters(['movement_type', 'product_id', 'warehouse_id'])}
              />
              <ThinkingGate
                query={movementRows}
                loading={t('inventory.transactionsLoading')}
                plan={movementRows.status === 'ready' && movementRows.data !== null ? inventoryMovementSteps(movementRows.data) : null}
              >
                {(list) =>
                  list.length === 0 ? (
                    <EmptyState title={t('inventory.transactionsEmpty')} />
                  ) : (
                    <DataTable caption={t('inventory.transactionsCaption')}>
                      <thead>
                        <tr>
                          <th scope="col">{t('inventory.columnTime')}</th>
                          <th scope="col">{t('inventory.columnSku')}</th>
                          <th scope="col">{t('inventory.columnWarehouse')}</th>
                          <th scope="col">{t('inventory.columnType')}</th>
                          <th scope="col">{t('inventory.columnQtyChange')}</th>
                          <th scope="col">{t('inventory.columnBalance')}</th>
                          <th scope="col">{t('inventory.columnReference')}</th>
                        </tr>
                      </thead>
                      <tbody>
                        {list.map((movement) => (
                          <tr key={movement.id}>
                            <td>{formatDateTime(movement.created_at)}</td>
                            <td><ProductLink productId={movement.product_id}>{movement.sku}</ProductLink></td>
                            <td>{movement.warehouse_code}</td>
                            <td>
                              <MovementBadge type={movement.movement_type} />
                            </td>
                            <td>{formatSignedQuantity(movement.quantity)}</td>
                            <td>{formatQuantity(movement.balance_after)}</td>
                            <td>{movementReference(movement)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </DataTable>
                  )
                }
              </ThinkingGate>
              <ListPager
                controlId="move-page-size"
                ready={movements.status === 'ready' && movements.data !== null}
                page={moves.page}
                size={moves.size}
                total={movements.data?.total ?? 0}
                onPage={moves.setPage}
                onSize={moves.setSize}
              />
            </>
          ) : null}
        </TabsPanel>
      </Tabs>
    </div>
  )
}

function movementReference(movement: InventoryMovement): string {
  return textOrDash(movement.receipt_number ?? movement.po_number ?? movement.note)
}
