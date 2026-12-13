from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, contains_eager, selectinload

from app import schemas
from app.errors import ConflictError, NotFoundError
from app.models import tables
from app.models.enums import LeadTimeSource
from app.services.access import scoped_supplier_id
from app.services.transactions import write_transaction

_RANK = {
    LeadTimeSource.SUPPLIER_DEFAULT: 0,
    LeadTimeSource.ITEM: 1,
    LeadTimeSource.ITEM_METHOD: 2,
}


@dataclass(frozen=True)
class LeadTime:
    days: int
    source: LeadTimeSource


def resolve_lead_time(
    supplier: tables.Supplier,
    product_id: int,
    shipping_method_id: int | None,
) -> LeadTime:
    rows = supplier.lead_times
    if shipping_method_id is not None:
        for row in rows:
            if row.product_id == product_id and row.shipping_method_id == shipping_method_id:
                return LeadTime(days=row.lead_time_days, source=LeadTimeSource.ITEM_METHOD)
    for row in rows:
        if row.product_id == product_id and row.shipping_method_id is None:
            return LeadTime(days=row.lead_time_days, source=LeadTimeSource.ITEM)
    return LeadTime(days=supplier.lead_time_days, source=LeadTimeSource.SUPPLIER_DEFAULT)


def effective_lead_time(po: tables.PurchaseOrder) -> LeadTime:
    supplier = po.supplier
    if not po.lines:
        return LeadTime(days=supplier.lead_time_days, source=LeadTimeSource.SUPPLIER_DEFAULT)
    chosen = resolve_lead_time(supplier, po.lines[0].product_id, po.shipping_method_id)
    for line in po.lines[1:]:
        resolved = resolve_lead_time(supplier, line.product_id, po.shipping_method_id)
        if (resolved.days, _RANK[resolved.source]) > (chosen.days, _RANK[chosen.source]):
            chosen = resolved
    return chosen


def upsert_stored_lead_time(
    session: Session,
    supplier: tables.Supplier,
    product: tables.Product,
    method: tables.ShippingMethod | None,
    days: int,
) -> tables.LeadTime:
    method_id = None if method is None else method.id
    row = _stored_row(session, supplier.id, product.id, method_id)
    now = datetime.now(UTC)
    if row is None:
        row = tables.LeadTime(
            supplier=supplier,
            product=product,
            shipping_method=method,
            lead_time_days=days,
            created_at=now,
            updated_at=now,
        )
        session.add(row)
    elif row.lead_time_days != days:
        row.lead_time_days = days
        row.updated_at = now
    session.flush()
    session.expire(supplier, ["lead_times"])
    return row


def list_lead_times(
    session: Session,
    user: tables.User,
    supplier_id: int | None,
    product_id: int | None,
) -> list[schemas.LeadTime]:
    statement = (
        select(tables.LeadTime)
        .join(tables.LeadTime.supplier)
        .join(tables.LeadTime.product)
        .options(
            contains_eager(tables.LeadTime.supplier),
            contains_eager(tables.LeadTime.product),
            selectinload(tables.LeadTime.shipping_method),
        )
        .order_by(
            tables.Supplier.code,
            tables.Product.sku,
            tables.LeadTime.shipping_method_id.asc().nulls_first(),
            tables.LeadTime.id,
        )
    )
    scope = scoped_supplier_id(user)
    if scope is not None:
        statement = statement.where(tables.LeadTime.supplier_id == scope)
    if supplier_id is not None:
        statement = statement.where(tables.LeadTime.supplier_id == supplier_id)
    if product_id is not None:
        statement = statement.where(tables.LeadTime.product_id == product_id)
    return [_out(row) for row in session.scalars(statement).all()]


def upsert_lead_time(
    session: Session,
    user: tables.User,
    payload: schemas.LeadTimeUpsert,
) -> schemas.LeadTime:
    del user
    with write_transaction(session):
        supplier = session.get(tables.Supplier, payload.supplier_id)
        if supplier is None:
            raise NotFoundError("supplier not found")
        if not supplier.is_active:
            raise ConflictError("inactive_supplier", "supplier is inactive")
        product = session.get(tables.Product, payload.product_id)
        if product is None:
            raise NotFoundError("product not found")
        if not product.is_active:
            raise ConflictError("inactive_product", "product is inactive")
        method = _active_method(session, payload.shipping_method_id)
        row = upsert_stored_lead_time(
            session,
            supplier,
            product,
            method,
            payload.lead_time_days,
        )
        return _out(row)


def delete_lead_time(session: Session, user: tables.User, lead_time_id: int) -> None:
    del user
    with write_transaction(session):
        row = session.get(tables.LeadTime, lead_time_id)
        if row is None:
            raise NotFoundError("lead time not found")
        supplier = session.get(tables.Supplier, row.supplier_id)
        session.delete(row)
        session.flush()
        if supplier is not None:
            session.expire(supplier, ["lead_times"])


def _stored_row(
    session: Session,
    supplier_id: int,
    product_id: int,
    method_id: int | None,
) -> tables.LeadTime | None:
    statement = select(tables.LeadTime).where(
        tables.LeadTime.supplier_id == supplier_id,
        tables.LeadTime.product_id == product_id,
    )
    if method_id is None:
        statement = statement.where(tables.LeadTime.shipping_method_id.is_(None))
    else:
        statement = statement.where(tables.LeadTime.shipping_method_id == method_id)
    return session.scalar(statement)


def _active_method(
    session: Session,
    shipping_method_id: int | None,
) -> tables.ShippingMethod | None:
    if shipping_method_id is None:
        return None
    method = session.get(tables.ShippingMethod, shipping_method_id)
    if method is None:
        raise NotFoundError("shipping method not found")
    if not method.is_active:
        raise ConflictError("inactive_shipping_method", "shipping method is inactive")
    return method


def _out(row: tables.LeadTime) -> schemas.LeadTime:
    method = row.shipping_method
    return schemas.LeadTime(
        id=row.id,
        supplier_id=row.supplier_id,
        supplier_name=row.supplier.name,
        product_id=row.product_id,
        product_sku=row.product.sku,
        product_name=row.product.name,
        shipping_method_id=row.shipping_method_id,
        shipping_method_name=None if method is None else method.name,
        lead_time_days=row.lead_time_days,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )
