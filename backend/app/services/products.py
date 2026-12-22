from collections import defaultdict
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from app import schemas
from app.errors import ConflictError, NotFoundError
from app.models import tables
from app.models.enums import PurchaseOrderStatus
from app.services.filters import active_only, apply_filters, contains_any, flag_equals, one_of
from app.services.pagination import page, paginate_scalars
from app.services.presenters import product_out, product_purchase_order_line_out
from app.services.transactions import write_transaction


def list_products(
    session: Session,
    q: str | None,
    supplier_id: list[int] | None,
    include_inactive: bool,
    is_active: bool | None,
    limit: int,
    offset: int,
) -> schemas.Page[schemas.Product]:
    statement = select(tables.Product).options(joinedload(tables.Product.default_supplier))
    statement = apply_filters(
        statement,
        [
            active_only(tables.Product.is_active, include_inactive),
            flag_equals(tables.Product.is_active, is_active),
            one_of(tables.Product.default_supplier_id, supplier_id),
            contains_any((tables.Product.sku, tables.Product.name), q),
        ],
    )
    rows, total = paginate_scalars(
        session,
        statement,
        limit=limit,
        offset=offset,
        order_by=(tables.Product.sku, tables.Product.id),
    )
    return page([product_out(row) for row in rows], total, limit=limit, offset=offset)


def create_product(session: Session, payload: schemas.ProductCreate) -> schemas.Product:
    with write_transaction(session):
        supplier = _supplier_or_none(session, payload.default_supplier_id)
        existing = session.scalar(
            select(tables.Product.id).where(tables.Product.sku == payload.sku)
        )
        if existing is not None:
            raise ConflictError("duplicate_sku", "sku already exists")
        now = datetime.now(UTC)
        row = tables.Product(
            sku=payload.sku,
            name=payload.name,
            description=payload.description,
            uom=payload.uom,
            standard_cost=payload.standard_cost,
            reorder_point=payload.reorder_point,
            is_active=True,
            created_at=now,
            updated_at=now,
        )
        if supplier is not None:
            row.default_supplier = supplier
        session.add(row)
        session.flush()
        return product_out(row)


def get_product(session: Session, product_id: int) -> schemas.Product:
    row = _load_product(session, product_id)
    if row is None:
        raise NotFoundError("product not found")
    return product_out(row)


def update_product(
    session: Session,
    product_id: int,
    payload: schemas.ProductUpdate,
) -> schemas.Product:
    with write_transaction(session):
        row = _load_product(session, product_id)
        if row is None:
            raise NotFoundError("product not found")
        changes = payload.model_dump(exclude_unset=True)
        supplier_changed = False
        if "default_supplier_id" in changes:
            supplier_id = changes.pop("default_supplier_id")
            supplier_changed = supplier_id != row.default_supplier_id
            if supplier_id is None:
                row.default_supplier = None
            else:
                supplier = session.get(tables.Supplier, supplier_id)
                if supplier is None:
                    raise NotFoundError("supplier not found")
                row.default_supplier = supplier
        if "sku" in changes and changes["sku"] != row.sku:
            taken = session.scalar(
                select(tables.Product.id).where(tables.Product.sku == changes["sku"])
            )
            if taken is not None:
                raise ConflictError("duplicate_sku", "sku already exists")
        changed = supplier_changed
        for key, value in changes.items():
            if getattr(row, key) != value:
                setattr(row, key, value)
                changed = True
        if changed:
            row.updated_at = datetime.now(UTC)
            session.flush()
        return product_out(row)


def _load_product(session: Session, product_id: int) -> tables.Product | None:
    return session.scalar(
        select(tables.Product)
        .where(tables.Product.id == product_id)
        .options(joinedload(tables.Product.default_supplier))
    )


def list_product_purchase_order_lines(
    session: Session,
    product_id: int,
    status: list[PurchaseOrderStatus] | None,
    open_only: bool,
    limit: int,
    offset: int,
) -> schemas.Page[schemas.ProductPurchaseOrderLine]:
    if _load_product(session, product_id) is None:
        raise NotFoundError("product not found")
    line = tables.PurchaseOrderLine
    order = tables.PurchaseOrder
    statement = (
        select(line)
        .join(order, order.id == line.purchase_order_id)
        .where(line.product_id == product_id)
    )
    open_status = (
        [PurchaseOrderStatus.SUBMITTED, PurchaseOrderStatus.PARTIALLY_RECEIVED]
        if open_only
        else None
    )
    remaining = (line.quantity_ordered - line.quantity_received > 0) if open_only else None
    statement = apply_filters(
        statement,
        [
            one_of(order.status, status),
            one_of(order.status, open_status),
            remaining,
        ],
    )
    rows, total = paginate_scalars(
        session,
        statement,
        limit=limit,
        offset=offset,
        order_by=(order.order_date.desc(), order.id.desc(), line.line_no.asc()),
    )
    loaded = _orders_for_lines(session, rows)
    shipments = _shipments_for_orders(session, list(loaded))
    return page(
        [
            product_purchase_order_line_out(
                loaded[row.purchase_order_id],
                next(item for item in loaded[row.purchase_order_id].lines if item.id == row.id),
                shipments.get(row.purchase_order_id, []),
            )
            for row in rows
        ],
        total,
        limit=limit,
        offset=offset,
    )


def _orders_for_lines(
    session: Session,
    rows: list[tables.PurchaseOrderLine],
) -> dict[int, tables.PurchaseOrder]:
    if not rows:
        return {}
    loaded = session.scalars(
        select(tables.PurchaseOrder)
        .where(tables.PurchaseOrder.id.in_([row.purchase_order_id for row in rows]))
        .options(
            joinedload(tables.PurchaseOrder.supplier).selectinload(tables.Supplier.lead_times),
            joinedload(tables.PurchaseOrder.warehouse),
            joinedload(tables.PurchaseOrder.shipping_method),
            selectinload(tables.PurchaseOrder.lines).joinedload(tables.PurchaseOrderLine.product),
        )
    ).unique()
    return {item.id: item for item in loaded}


def _shipments_for_orders(
    session: Session,
    order_ids: list[int],
) -> dict[int, list[tables.Shipment]]:
    if not order_ids:
        return {}
    rows = session.scalars(
        select(tables.Shipment)
        .where(tables.Shipment.purchase_order_id.in_(order_ids))
        .options(selectinload(tables.Shipment.lines))
        .order_by(tables.Shipment.id.desc())
    ).all()
    grouped: dict[int, list[tables.Shipment]] = defaultdict(list)
    for row in rows:
        grouped[row.purchase_order_id].append(row)
    return grouped


def _supplier_or_none(session: Session, supplier_id: int | None) -> tables.Supplier | None:
    if supplier_id is None:
        return None
    supplier = session.get(tables.Supplier, supplier_id)
    if supplier is None:
        raise NotFoundError("supplier not found")
    return supplier
