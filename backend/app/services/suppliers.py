from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import schemas
from app.errors import ConflictError, NotFoundError
from app.models import tables
from app.services.access import scoped_supplier_id
from app.services.filters import active_only, apply_filters, contains_any, flag_equals
from app.services.pagination import page, paginate_scalars
from app.services.presenters import supplier_out
from app.services.transactions import write_transaction


def list_suppliers(
    session: Session,
    user: tables.User,
    q: str | None,
    include_inactive: bool,
    is_active: bool | None,
    limit: int,
    offset: int,
) -> schemas.Page[schemas.Supplier]:
    statement = select(tables.Supplier)
    scope = scoped_supplier_id(user)
    if scope is not None:
        statement = statement.where(tables.Supplier.id == scope)
    statement = apply_filters(
        statement,
        [
            active_only(tables.Supplier.is_active, include_inactive),
            flag_equals(tables.Supplier.is_active, is_active),
            contains_any((tables.Supplier.code, tables.Supplier.name), q),
        ],
    )
    rows, total = paginate_scalars(
        session,
        statement,
        limit=limit,
        offset=offset,
        order_by=(tables.Supplier.code, tables.Supplier.id),
    )
    return page([supplier_out(row) for row in rows], total, limit=limit, offset=offset)


def create_supplier(session: Session, payload: schemas.SupplierCreate) -> schemas.Supplier:
    with write_transaction(session):
        existing = session.scalar(
            select(tables.Supplier.id).where(tables.Supplier.code == payload.code)
        )
        if existing is not None:
            raise ConflictError("duplicate_code", "supplier code already exists")
        now = datetime.now(UTC)
        row = tables.Supplier(
            code=payload.code,
            name=payload.name,
            contact_name=payload.contact_name,
            email=payload.email,
            phone=payload.phone,
            lead_time_days=payload.lead_time_days,
            is_active=True,
            created_at=now,
            updated_at=now,
        )
        session.add(row)
        session.flush()
        return supplier_out(row)


def get_supplier(session: Session, user: tables.User, supplier_id: int) -> schemas.Supplier:
    statement = select(tables.Supplier).where(tables.Supplier.id == supplier_id)
    scope = scoped_supplier_id(user)
    if scope is not None:
        statement = statement.where(tables.Supplier.id == scope)
    row = session.scalar(statement)
    if row is None:
        raise NotFoundError("supplier not found")
    return supplier_out(row)


def update_supplier(
    session: Session,
    supplier_id: int,
    payload: schemas.SupplierUpdate,
) -> schemas.Supplier:
    with write_transaction(session):
        row = session.get(tables.Supplier, supplier_id)
        if row is None:
            raise NotFoundError("supplier not found")
        changes = payload.model_dump(exclude_unset=True)
        if "code" in changes and changes["code"] != row.code:
            taken = session.scalar(
                select(tables.Supplier.id).where(tables.Supplier.code == changes["code"])
            )
            if taken is not None:
                raise ConflictError("duplicate_code", "supplier code already exists")
        changed = False
        for key, value in changes.items():
            if getattr(row, key) != value:
                setattr(row, key, value)
                changed = True
        if changed:
            row.updated_at = datetime.now(UTC)
        return supplier_out(row)
