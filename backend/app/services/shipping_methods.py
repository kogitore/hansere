from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import schemas
from app.errors import ConflictError, DomainError, NotFoundError
from app.models import tables
from app.services.access import is_satellite
from app.services.filters import active_only, apply_filters, flag_equals, one_of
from app.services.pagination import page, paginate_scalars
from app.services.transactions import write_transaction


def list_shipping_methods(
    session: Session,
    user: tables.User,
    include_inactive: bool,
    mode: list[schemas.ShippingMode] | None,
    is_default: bool | None,
    is_active: bool | None,
    limit: int,
    offset: int,
) -> schemas.Page[schemas.ShippingMethod]:
    statement = select(tables.ShippingMethod)
    if is_satellite(user):
        statement = statement.where(tables.ShippingMethod.is_active.is_(True))
    statement = apply_filters(
        statement,
        [
            None
            if is_satellite(user)
            else active_only(tables.ShippingMethod.is_active, include_inactive),
            one_of(tables.ShippingMethod.mode, mode),
            flag_equals(tables.ShippingMethod.is_default, is_default),
            flag_equals(tables.ShippingMethod.is_active, is_active),
        ],
    )
    rows, total = paginate_scalars(
        session,
        statement,
        limit=limit,
        offset=offset,
        order_by=(tables.ShippingMethod.code, tables.ShippingMethod.id),
    )
    return page(
        [schemas.ShippingMethod.model_validate(row) for row in rows],
        total,
        limit=limit,
        offset=offset,
    )


def create_shipping_method(
    session: Session,
    payload: schemas.ShippingMethodCreate,
) -> schemas.ShippingMethod:
    with write_transaction(session):
        taken = session.scalar(
            select(tables.ShippingMethod.id).where(tables.ShippingMethod.code == payload.code)
        )
        if taken is not None:
            raise ConflictError("duplicate_code", "shipping method code already exists")
        if payload.is_default:
            _clear_defaults(session)
        elif not _default_exists(session):
            raise ConflictError("default_required", "a default shipping method is required")
        now = datetime.now(UTC)
        row = tables.ShippingMethod(
            code=payload.code,
            name=payload.name,
            mode=payload.mode,
            transit_days_min=payload.transit_days_min,
            transit_days_max=payload.transit_days_max,
            is_default=payload.is_default,
            is_active=True,
            created_at=now,
            updated_at=now,
        )
        session.add(row)
        session.flush()
        return schemas.ShippingMethod.model_validate(row)


def get_shipping_method(
    session: Session,
    user: tables.User,
    shipping_method_id: int,
) -> schemas.ShippingMethod:
    statement = select(tables.ShippingMethod).where(tables.ShippingMethod.id == shipping_method_id)
    if is_satellite(user):
        statement = statement.where(tables.ShippingMethod.is_active.is_(True))
    row = session.scalar(statement)
    if row is None:
        raise NotFoundError("shipping method not found")
    return schemas.ShippingMethod.model_validate(row)


def update_shipping_method(
    session: Session,
    shipping_method_id: int,
    payload: schemas.ShippingMethodUpdate,
) -> schemas.ShippingMethod:
    with write_transaction(session):
        row = session.scalar(
            select(tables.ShippingMethod)
            .where(tables.ShippingMethod.id == shipping_method_id)
            .with_for_update()
        )
        if row is None:
            raise NotFoundError("shipping method not found")
        changes = payload.model_dump(exclude_unset=True)
        if "code" in changes and changes["code"] != row.code:
            taken = session.scalar(
                select(tables.ShippingMethod.id).where(
                    tables.ShippingMethod.code == changes["code"]
                )
            )
            if taken is not None:
                raise ConflictError("duplicate_code", "shipping method code already exists")
        new_min = changes.get("transit_days_min", row.transit_days_min)
        new_max = changes.get("transit_days_max", row.transit_days_max)
        if new_min > new_max:
            raise DomainError(
                422,
                "invalid_transit_days",
                "transit_days_min must be less than or equal to transit_days_max",
            )
        if row.is_default and (
            changes.get("is_default") is False or changes.get("is_active") is False
        ):
            raise ConflictError(
                "default_required",
                "the default shipping method cannot be cleared or deactivated",
            )
        if changes.get("is_default") is True and not row.is_default:
            _clear_defaults(session)
        changed = False
        for key, value in changes.items():
            if getattr(row, key) != value:
                setattr(row, key, value)
                changed = True
        if changed:
            row.updated_at = datetime.now(UTC)
        session.flush()
        return schemas.ShippingMethod.model_validate(row)


def _default_exists(session: Session) -> bool:
    found = session.scalar(
        select(tables.ShippingMethod.id).where(tables.ShippingMethod.is_default.is_(True))
    )
    return found is not None


def _clear_defaults(session: Session) -> None:
    rows = session.scalars(
        select(tables.ShippingMethod)
        .where(tables.ShippingMethod.is_default.is_(True))
        .with_for_update()
    ).all()
    now = datetime.now(UTC)
    for current in rows:
        current.is_default = False
        current.updated_at = now
    session.flush()
