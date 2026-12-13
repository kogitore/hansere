from sqlalchemy import select
from sqlalchemy.orm import Session

from app import schemas
from app.errors import NotFoundError
from app.models import tables
from app.services.filters import active_only, apply_filters, flag_equals
from app.services.pagination import page, paginate_scalars
from app.services.presenters import warehouse_out


def list_warehouses(
    session: Session,
    include_inactive: bool,
    is_active: bool | None,
    limit: int,
    offset: int,
) -> schemas.Page[schemas.Warehouse]:
    statement = apply_filters(
        select(tables.Warehouse),
        [
            active_only(tables.Warehouse.is_active, include_inactive),
            flag_equals(tables.Warehouse.is_active, is_active),
        ],
    )
    rows, total = paginate_scalars(
        session,
        statement,
        limit=limit,
        offset=offset,
        order_by=(tables.Warehouse.code, tables.Warehouse.id),
    )
    return page([warehouse_out(row) for row in rows], total, limit=limit, offset=offset)


def get_warehouse(session: Session, warehouse_id: int) -> schemas.Warehouse:
    row = session.get(tables.Warehouse, warehouse_id)
    if row is None:
        raise NotFoundError("warehouse not found")
    return warehouse_out(row)
