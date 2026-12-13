from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, contains_eager, joinedload, selectinload

from app import schemas
from app.errors import ConflictError, NotFoundError
from app.models import tables
from app.services.access import scoped_supplier_id
from app.services.filters import active_only, apply_filters, flag_equals, one_of
from app.services.lead_times import upsert_stored_lead_time
from app.services.pagination import page, paginate_scalars
from app.services.presenters import approved_supplier_out
from app.services.transactions import write_transaction

_DUPLICATE = "uq_approved_suppliers_product_id_supplier_id"


def list_approved_suppliers(
    session: Session,
    user: tables.User,
    product_id: list[int] | None,
    supplier_id: list[int] | None,
    shipping_method_id: list[int] | None,
    include_inactive: bool,
    is_active: bool | None,
    limit: int,
    offset: int,
) -> schemas.Page[schemas.ApprovedSupplier]:
    statement = (
        select(tables.ApprovedSupplier)
        .join(tables.Product, tables.Product.id == tables.ApprovedSupplier.product_id)
        .join(tables.Supplier, tables.Supplier.id == tables.ApprovedSupplier.supplier_id)
        .options(
            contains_eager(tables.ApprovedSupplier.product),
            contains_eager(tables.ApprovedSupplier.supplier).selectinload(
                tables.Supplier.lead_times
            ),
            selectinload(tables.ApprovedSupplier.shipping_method),
        )
    )
    scope = scoped_supplier_id(user)
    if scope is not None:
        statement = statement.where(
            tables.ApprovedSupplier.supplier_id == scope,
            tables.ApprovedSupplier.is_active.is_(True),
        )
    statement = apply_filters(
        statement,
        [
            (
                None
                if scope is not None
                else active_only(tables.ApprovedSupplier.is_active, include_inactive)
            ),
            one_of(tables.ApprovedSupplier.product_id, product_id),
            one_of(tables.ApprovedSupplier.supplier_id, supplier_id),
            one_of(tables.ApprovedSupplier.shipping_method_id, shipping_method_id),
            flag_equals(tables.ApprovedSupplier.is_active, is_active),
        ],
    )
    rows, total = paginate_scalars(
        session,
        statement,
        limit=limit,
        offset=offset,
        order_by=(tables.Product.sku, tables.Supplier.code, tables.ApprovedSupplier.id),
    )
    return page([approved_supplier_out(row) for row in rows], total, limit=limit, offset=offset)


def create_approved_supplier(
    session: Session,
    user: tables.User,
    payload: schemas.ApprovedSupplierCreate,
) -> schemas.ApprovedSupplier:
    with write_transaction(session):
        product = session.get(tables.Product, payload.product_id)
        if product is None:
            raise NotFoundError("product not found")
        supplier = session.get(tables.Supplier, payload.supplier_id)
        if supplier is None:
            raise NotFoundError("supplier not found")
        existing = session.scalar(
            select(tables.ApprovedSupplier.id).where(
                tables.ApprovedSupplier.product_id == payload.product_id,
                tables.ApprovedSupplier.supplier_id == payload.supplier_id,
            )
        )
        if existing is not None:
            raise ConflictError(
                "duplicate_approved_supplier",
                "approved supplier already exists",
            )
        method = _active_method(session, payload.shipping_method_id)
        now = datetime.now(UTC)
        row = tables.ApprovedSupplier(
            product=product,
            supplier=supplier,
            shipping_method=method,
            unit_price=payload.unit_price,
            min_order_qty=payload.min_order_qty,
            is_active=True,
            created_at=now,
            updated_at=now,
        )
        session.add(row)
        try:
            session.flush()
        except IntegrityError as exc:
            if _constraint_name(exc) != _DUPLICATE:
                raise
            raise ConflictError(
                "duplicate_approved_supplier",
                "approved supplier already exists",
            ) from exc
        upsert_stored_lead_time(session, supplier, product, method, payload.lead_time_days)
        return approved_supplier_out(row)


def update_approved_supplier(
    session: Session,
    user: tables.User,
    approved_supplier_id: int,
    payload: schemas.ApprovedSupplierUpdate,
) -> schemas.ApprovedSupplier:
    with write_transaction(session):
        row = session.scalar(
            select(tables.ApprovedSupplier)
            .where(tables.ApprovedSupplier.id == approved_supplier_id)
            .options(
                joinedload(tables.ApprovedSupplier.product),
                joinedload(tables.ApprovedSupplier.supplier).selectinload(
                    tables.Supplier.lead_times
                ),
                selectinload(tables.ApprovedSupplier.shipping_method),
            )
            .with_for_update(of=tables.ApprovedSupplier)
        )
        if row is None:
            raise NotFoundError("approved supplier not found")
        changes = payload.model_dump(exclude_unset=True)
        lead_days = changes.pop("lead_time_days", None)
        changed = False
        if "shipping_method_id" in changes:
            method = _active_method(session, changes.pop("shipping_method_id"))
            method_id = None if method is None else method.id
            if row.shipping_method_id != method_id:
                row.shipping_method = method
                changed = True
        for key, value in changes.items():
            if getattr(row, key) != value:
                setattr(row, key, value)
                changed = True
        if changed:
            row.updated_at = datetime.now(UTC)
        if lead_days is not None:
            upsert_stored_lead_time(
                session,
                row.supplier,
                row.product,
                row.shipping_method,
                lead_days,
            )
        session.flush()
        return approved_supplier_out(row)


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


def _constraint_name(exc: IntegrityError) -> str:
    origin = exc.orig
    diag = getattr(origin, "diag", None)
    name = getattr(diag, "constraint_name", None)
    return name if isinstance(name, str) else ""
