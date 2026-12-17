from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from app import schemas
from app.errors import ConflictError, ForbiddenError, NotFoundError
from app.models import tables
from app.models.enums import PurchaseOrderStatus
from app.services.access import is_satellite, scoped_supplier_id
from app.services.filters import apply_filters, one_of, promise_statuses
from app.services.numbering import format_po_number, temporary_document_number
from app.services.pagination import page, paginate_scalars
from app.services.presenters import (
    assign_po_eta,
    purchase_order_out,
    purchase_order_summary_out,
    taipei_today,
)
from app.services.transactions import write_transaction


def list_purchase_orders(
    session: Session,
    user: tables.User,
    status: list[PurchaseOrderStatus] | None,
    promise_status: list[schemas.PromiseStatus] | None,
    supplier_id: list[int] | None,
    warehouse_id: list[int] | None,
    shipping_method_id: list[int] | None,
    limit: int,
    offset: int,
) -> schemas.Page[schemas.PurchaseOrderSummary]:
    statement = select(tables.PurchaseOrder).options(
        joinedload(tables.PurchaseOrder.supplier),
        joinedload(tables.PurchaseOrder.warehouse),
        joinedload(tables.PurchaseOrder.shipping_method),
        selectinload(tables.PurchaseOrder.lines),
    )
    scope = scoped_supplier_id(user)
    if scope is not None:
        statement = statement.where(tables.PurchaseOrder.supplier_id == scope)
    statement = apply_filters(
        statement,
        [
            one_of(tables.PurchaseOrder.status, status),
            promise_statuses(promise_status),
            one_of(tables.PurchaseOrder.supplier_id, supplier_id),
            one_of(tables.PurchaseOrder.warehouse_id, warehouse_id),
            one_of(tables.PurchaseOrder.shipping_method_id, shipping_method_id),
        ],
    )
    rows, total = paginate_scalars(
        session,
        statement,
        limit=limit,
        offset=offset,
        order_by=(tables.PurchaseOrder.id.desc(),),
    )
    return page(
        [purchase_order_summary_out(row) for row in rows],
        total,
        limit=limit,
        offset=offset,
    )


def create_purchase_order(
    session: Session,
    payload: schemas.PurchaseOrderCreate,
) -> schemas.PurchaseOrder:
    with write_transaction(session):
        supplier = _active_supplier(session, payload.supplier_id)
        warehouse = _active_warehouse(session, payload.warehouse_id)
        products = _active_products(session, [line.product_id for line in payload.lines])
        method = _resolve_shipping_method(session, payload.shipping_method_id)
        now = datetime.now(UTC)
        po = tables.PurchaseOrder(
            po_number=temporary_document_number(),
            supplier=supplier,
            warehouse=warehouse,
            shipping_method=method,
            status=PurchaseOrderStatus.DRAFT,
            order_date=taipei_today(),
            need_by_date=payload.need_by_date,
            notes=payload.notes,
            created_at=now,
            updated_at=now,
        )
        session.add(po)
        _replace_lines(po, payload, products)
        session.flush()
        po.po_number = format_po_number(po.id, now)
        return purchase_order_out(po)


def get_purchase_order(
    session: Session,
    user: tables.User,
    purchase_order_id: int,
) -> schemas.PurchaseOrder:
    return purchase_order_out(visible_purchase_order(session, user, purchase_order_id))


def visible_purchase_order(
    session: Session,
    user: tables.User,
    purchase_order_id: int,
    *,
    satellite_only: bool = False,
    lock: bool = False,
) -> tables.PurchaseOrder:
    statement = (
        select(tables.PurchaseOrder)
        .where(tables.PurchaseOrder.id == purchase_order_id)
        .options(*_purchase_order_loads())
    )
    scope = scoped_supplier_id(user)
    if scope is not None:
        statement = statement.where(tables.PurchaseOrder.supplier_id == scope)
    if lock:
        statement = statement.with_for_update(of=tables.PurchaseOrder).execution_options(
            populate_existing=True
        )
    po = session.scalar(statement)
    if po is None:
        raise NotFoundError("purchase order not found")
    if satellite_only and not is_satellite(user):
        raise ForbiddenError("Satellite role required")
    return po


def update_purchase_order(
    session: Session,
    purchase_order_id: int,
    payload: schemas.PurchaseOrderCreate,
) -> schemas.PurchaseOrder:
    with write_transaction(session):
        po = _lock_purchase_order(session, purchase_order_id)
        if po.status != PurchaseOrderStatus.DRAFT:
            raise ConflictError("invalid_status", "purchase order cannot be changed")
        supplier = _active_supplier(session, payload.supplier_id)
        warehouse = _active_warehouse(session, payload.warehouse_id)
        products = _active_products(session, [line.product_id for line in payload.lines])
        method = _resolve_shipping_method(session, payload.shipping_method_id)
        po.supplier = supplier
        po.warehouse = warehouse
        po.shipping_method = method
        po.need_by_date = payload.need_by_date
        po.notes = payload.notes
        po.updated_at = datetime.now(UTC)
        po.lines.clear()
        session.flush()
        _replace_lines(po, payload, products)
        session.flush()
        return purchase_order_out(po)


def submit_purchase_order(
    session: Session,
    purchase_order_id: int,
    user: tables.User,
) -> schemas.PurchaseOrder:
    with write_transaction(session):
        po = _lock_purchase_order(session, purchase_order_id)
        if po.status != PurchaseOrderStatus.DRAFT:
            raise ConflictError("invalid_status", "purchase order cannot be submitted")
        now = datetime.now(UTC)
        po.status = PurchaseOrderStatus.SUBMITTED
        po.submitted_at = now
        po.submitted_by_user = user
        po.updated_at = now
        assign_po_eta(po)
        return purchase_order_out(po)


def cancel_purchase_order(session: Session, purchase_order_id: int) -> schemas.PurchaseOrder:
    with write_transaction(session):
        po = _lock_purchase_order(session, purchase_order_id)
        lines = session.scalars(
            select(tables.PurchaseOrderLine)
            .where(tables.PurchaseOrderLine.purchase_order_id == po.id)
            .order_by(tables.PurchaseOrderLine.id)
            .with_for_update()
        ).all()
        allowed = po.status in (PurchaseOrderStatus.DRAFT, PurchaseOrderStatus.SUBMITTED)
        received = any(line.quantity_received > 0 for line in lines)
        if not allowed or received:
            raise ConflictError("invalid_status", "purchase order cannot be cancelled")
        now = datetime.now(UTC)
        po.status = PurchaseOrderStatus.CANCELLED
        po.cancelled_at = now
        po.updated_at = now
        return purchase_order_out(po)


def _replace_lines(
    po: tables.PurchaseOrder,
    payload: schemas.PurchaseOrderCreate,
    products: dict[int, tables.Product],
) -> None:
    for index, line in enumerate(payload.lines, start=1):
        po.lines.append(
            tables.PurchaseOrderLine(
                line_no=index,
                product=products[line.product_id],
                quantity_ordered=line.quantity_ordered,
                quantity_received=0,
                unit_cost=line.unit_cost,
            )
        )


def _lock_purchase_order(session: Session, purchase_order_id: int) -> tables.PurchaseOrder:
    row = session.scalar(
        select(tables.PurchaseOrder)
        .where(tables.PurchaseOrder.id == purchase_order_id)
        .options(*_purchase_order_loads())
        .with_for_update(of=tables.PurchaseOrder)
        .execution_options(populate_existing=True)
    )
    if row is None:
        raise NotFoundError("purchase order not found")
    return row


def _purchase_order_loads() -> tuple[object, ...]:
    return (
        joinedload(tables.PurchaseOrder.supplier),
        joinedload(tables.PurchaseOrder.warehouse),
        joinedload(tables.PurchaseOrder.shipping_method),
        selectinload(tables.PurchaseOrder.lines).joinedload(tables.PurchaseOrderLine.product),
        selectinload(tables.PurchaseOrder.receipts).selectinload(tables.GoodsReceipt.lines),
        joinedload(tables.PurchaseOrder.submitted_by_user),
    )


def _resolve_shipping_method(
    session: Session,
    shipping_method_id: int | None,
) -> tables.ShippingMethod:
    if shipping_method_id is None:
        method = session.scalar(
            select(tables.ShippingMethod).where(
                tables.ShippingMethod.is_default.is_(True),
                tables.ShippingMethod.is_active.is_(True),
            )
        )
        if method is None:
            raise ConflictError(
                "default_required",
                "an active default shipping method is required",
            )
        return method
    method = session.get(tables.ShippingMethod, shipping_method_id)
    if method is None:
        raise NotFoundError("shipping method not found")
    if not method.is_active:
        raise ConflictError("inactive_shipping_method", "shipping method is inactive")
    return method


def _active_supplier(session: Session, supplier_id: int) -> tables.Supplier:
    supplier = session.get(tables.Supplier, supplier_id)
    if supplier is None:
        raise NotFoundError("supplier not found")
    if not supplier.is_active:
        raise ConflictError("inactive_supplier", "supplier is inactive")
    return supplier


def _active_warehouse(session: Session, warehouse_id: int) -> tables.Warehouse:
    warehouse = session.get(tables.Warehouse, warehouse_id)
    if warehouse is None:
        raise NotFoundError("warehouse not found")
    if not warehouse.is_active:
        raise ConflictError("inactive_warehouse", "warehouse is inactive")
    return warehouse


def _active_products(session: Session, product_ids: list[int]) -> dict[int, tables.Product]:
    rows = session.scalars(select(tables.Product).where(tables.Product.id.in_(product_ids))).all()
    found = {row.id: row for row in rows}
    for product_id in product_ids:
        product = found.get(product_id)
        if product is None:
            raise NotFoundError("product not found")
        if not product.is_active:
            raise ConflictError("inactive_product", "product is inactive")
    return found
