from sqlalchemy import and_, func, or_, select, true
from sqlalchemy.orm import Session, aliased

from app import schemas
from app.models import tables
from app.models.enums import MovementType, PurchaseOrderStatus
from app.services.filters import apply_filters, below_reorder, contains_any, one_of
from app.services.pagination import page, paginate_rows

_OPEN_STATUSES = (
    PurchaseOrderStatus.SUBMITTED.value,
    PurchaseOrderStatus.PARTIALLY_RECEIVED.value,
)


def list_inventory(
    session: Session,
    warehouse_id: list[int] | None,
    product_id: list[int] | None,
    q: str | None,
    below_reorder_only: bool | None,
    limit: int,
    offset: int,
) -> schemas.Page[schemas.InventoryItem]:
    open_quantity = (
        select(
            tables.PurchaseOrderLine.product_id.label("product_id"),
            tables.PurchaseOrder.warehouse_id.label("warehouse_id"),
            func.sum(
                tables.PurchaseOrderLine.quantity_ordered
                - tables.PurchaseOrderLine.quantity_received
            ).label("quantity_on_order"),
        )
        .join(
            tables.PurchaseOrder,
            tables.PurchaseOrder.id == tables.PurchaseOrderLine.purchase_order_id,
        )
        .where(tables.PurchaseOrder.status.in_(_OPEN_STATUSES))
        .group_by(tables.PurchaseOrderLine.product_id, tables.PurchaseOrder.warehouse_id)
        .subquery()
    )
    on_hand_expr = func.coalesce(tables.InventoryBalance.quantity_on_hand, 0)
    on_order_expr = func.coalesce(open_quantity.c.quantity_on_order, 0)
    if product_id:
        visible = or_(
            tables.Warehouse.is_active.is_(True),
            on_hand_expr != 0,
            on_order_expr != 0,
        )
    else:
        visible = and_(
            tables.Product.is_active.is_(True),
            tables.Warehouse.is_active.is_(True),
        )
    statement = (
        select(
            tables.Product.id.label("product_id"),
            tables.Product.sku,
            tables.Product.name.label("product_name"),
            tables.Product.uom,
            tables.Warehouse.id.label("warehouse_id"),
            tables.Warehouse.code.label("warehouse_code"),
            on_hand_expr.label("quantity_on_hand"),
            on_order_expr.label("quantity_on_order"),
            tables.Product.reorder_point,
        )
        .select_from(tables.Product)
        .join(tables.Warehouse, true())
        .outerjoin(
            tables.InventoryBalance,
            and_(
                tables.InventoryBalance.product_id == tables.Product.id,
                tables.InventoryBalance.warehouse_id == tables.Warehouse.id,
            ),
        )
        .outerjoin(
            open_quantity,
            and_(
                open_quantity.c.product_id == tables.Product.id,
                open_quantity.c.warehouse_id == tables.Warehouse.id,
            ),
        )
        .where(visible)
    )
    statement = apply_filters(
        statement,
        [
            one_of(tables.Warehouse.id, warehouse_id),
            one_of(tables.Product.id, product_id),
            contains_any((tables.Product.sku, tables.Product.name), q),
            below_reorder(on_hand_expr, tables.Product.reorder_point, below_reorder_only),
        ],
    )
    found, total = paginate_rows(
        session,
        statement,
        limit=limit,
        offset=offset,
        order_by=(
            tables.Product.sku,
            tables.Warehouse.code,
            tables.Product.id,
            tables.Warehouse.id,
        ),
    )
    items: list[schemas.InventoryItem] = []
    for row in found:
        on_hand = int(row.quantity_on_hand or 0)
        on_order = int(row.quantity_on_order or 0)
        reorder_point = int(row.reorder_point)
        items.append(
            schemas.InventoryItem(
                product_id=row.product_id,
                sku=row.sku,
                product_name=row.product_name,
                uom=row.uom,
                warehouse_id=row.warehouse_id,
                warehouse_code=row.warehouse_code,
                quantity_on_hand=on_hand,
                quantity_on_order=on_order,
                reorder_point=reorder_point,
                below_reorder=on_hand < reorder_point,
            )
        )
    return page(items, total, limit=limit, offset=offset)


def list_inventory_movements(
    session: Session,
    product_id: list[int] | None,
    warehouse_id: list[int] | None,
    movement_type: list[MovementType] | None,
    limit: int,
    offset: int,
) -> schemas.Page[schemas.InventoryMovement]:
    direct_line = aliased(tables.GoodsReceiptLine)
    correction = aliased(tables.GoodsReceiptCorrection)
    correction_line = aliased(tables.GoodsReceiptLine)
    direct_receipt = aliased(tables.GoodsReceipt)
    correction_receipt = aliased(tables.GoodsReceipt)
    direct_order = aliased(tables.PurchaseOrder)
    correction_order = aliased(tables.PurchaseOrder)
    statement = (
        select(
            tables.InventoryMovement,
            tables.Product.sku,
            tables.Product.name,
            tables.Warehouse.code,
            func.coalesce(direct_receipt.id, correction_receipt.id),
            func.coalesce(direct_receipt.receipt_number, correction_receipt.receipt_number),
            func.coalesce(direct_order.id, correction_order.id),
            func.coalesce(direct_order.po_number, correction_order.po_number),
        )
        .join(tables.Product, tables.Product.id == tables.InventoryMovement.product_id)
        .join(tables.Warehouse, tables.Warehouse.id == tables.InventoryMovement.warehouse_id)
        .outerjoin(
            direct_line,
            direct_line.id == tables.InventoryMovement.goods_receipt_line_id,
        )
        .outerjoin(direct_receipt, direct_receipt.id == direct_line.goods_receipt_id)
        .outerjoin(direct_order, direct_order.id == direct_receipt.purchase_order_id)
        .outerjoin(
            correction,
            correction.id == tables.InventoryMovement.goods_receipt_correction_id,
        )
        .outerjoin(correction_line, correction_line.id == correction.goods_receipt_line_id)
        .outerjoin(correction_receipt, correction_receipt.id == correction_line.goods_receipt_id)
        .outerjoin(correction_order, correction_order.id == correction_receipt.purchase_order_id)
    )
    statement = apply_filters(
        statement,
        [
            one_of(tables.InventoryMovement.product_id, product_id),
            one_of(tables.InventoryMovement.warehouse_id, warehouse_id),
            one_of(tables.InventoryMovement.movement_type, movement_type),
        ],
    )
    found, total = paginate_rows(
        session,
        statement,
        limit=limit,
        offset=offset,
        order_by=(
            tables.InventoryMovement.created_at.desc(),
            tables.InventoryMovement.id.desc(),
        ),
    )
    movements: list[schemas.InventoryMovement] = []
    for row in found:
        (
            movement,
            sku,
            product_name,
            warehouse_code,
            goods_receipt_id,
            receipt_number,
            po_id,
            po_number,
        ) = row
        movements.append(
            schemas.InventoryMovement(
                id=movement.id,
                product_id=movement.product_id,
                sku=sku,
                product_name=product_name,
                warehouse_id=movement.warehouse_id,
                warehouse_code=warehouse_code,
                movement_type=movement.movement_type,
                quantity=movement.quantity,
                balance_after=movement.balance_after,
                goods_receipt_id=goods_receipt_id,
                receipt_number=receipt_number,
                purchase_order_id=po_id,
                po_number=po_number,
                note=movement.note,
                created_at=movement.created_at,
            )
        )
    return page(movements, total, limit=limit, offset=offset)
