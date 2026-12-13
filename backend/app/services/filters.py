from collections.abc import Callable, Sequence
from datetime import date, timedelta
from enum import Enum
from typing import Any

from sqlalchemy import ColumnElement, and_, or_, select
from sqlalchemy.sql import Select, func

from app.models import tables
from app.schemas import CertificateStatus, PromiseStatus
from app.services.search import contains_pattern


def apply_filters(
    statement: Select[Any],
    conditions: Sequence[ColumnElement[bool] | None],
) -> Select[Any]:
    active = [condition for condition in conditions if condition is not None]
    if not active:
        return statement
    return statement.where(*active)


def restrict[T](items: Sequence[T], checks: Sequence[Callable[[T], bool] | None]) -> list[T]:
    active = [check for check in checks if check is not None]
    if not active:
        return list(items)
    return [item for item in items if all(check(item) for check in active)]


def one_of(column: Any, values: Sequence[object] | None) -> ColumnElement[bool] | None:
    if not values:
        return None
    return column.in_([_stored(value) for value in values])


def flag_equals(column: Any, value: bool | None) -> ColumnElement[bool] | None:
    if value is None:
        return None
    return column.is_(value)


def active_only(column: Any, include_inactive: bool) -> ColumnElement[bool] | None:
    if include_inactive:
        return None
    return column.is_(True)


def contains_any(columns: Sequence[Any], q: str | None) -> ColumnElement[bool] | None:
    if q is None or q == "":
        return None
    pattern = contains_pattern(q)
    return or_(*[column.ilike(pattern, escape="\\") for column in columns])


def choice_check[T](
    read: Callable[[T], object],
    values: Sequence[object] | None,
) -> Callable[[T], bool] | None:
    if not values:
        return None
    allowed = {_stored(value) for value in values}
    return lambda item: _stored(read(item)) in allowed


def flag_check[T](read: Callable[[T], bool], value: bool | None) -> Callable[[T], bool] | None:
    if value is None:
        return None
    return lambda item: read(item) is value


def related_in(has: Callable[[Any], Any], column: Any, values: Sequence[object] | None) -> Any:
    if not values:
        return None
    return has(column.in_([_stored(value) for value in values]))


def below_reorder(
    on_hand: Any,
    reorder_point: Any,
    value: bool | None,
) -> ColumnElement[bool] | None:
    if value is None:
        return None
    if value:
        return on_hand < reorder_point
    return on_hand >= reorder_point


def promise_statuses(values: Sequence[PromiseStatus] | None) -> ColumnElement[bool] | None:
    if not values:
        return None
    line = tables.PurchaseOrderLine
    order = tables.PurchaseOrder
    total = (
        select(func.count())
        .select_from(line)
        .where(line.purchase_order_id == order.id)
        .scalar_subquery()
    )
    missing = (
        select(func.count())
        .select_from(line)
        .where(line.purchase_order_id == order.id, line.promised_date.is_(None))
        .scalar_subquery()
    )
    checks: list[ColumnElement[bool]] = []
    for value in values:
        if value == PromiseStatus.UNCONFIRMED:
            checks.append(or_(total == 0, missing == total))
        elif value == PromiseStatus.CONFIRMED:
            checks.append(and_(total > 0, missing == 0))
        else:
            checks.append(and_(missing > 0, missing < total))
    return checks[0] if len(checks) == 1 else or_(*checks)


def certificate_statuses(
    values: Sequence[CertificateStatus] | None,
    today: date,
) -> ColumnElement[bool] | None:
    if not values:
        return None
    column = tables.SupplierCertificate.expires_on
    limit = today + timedelta(days=30)
    checks: list[ColumnElement[bool]] = []
    for value in values:
        if value == CertificateStatus.EXPIRED:
            checks.append(column < today)
        elif value == CertificateStatus.EXPIRING:
            checks.append(and_(column >= today, column <= limit))
        else:
            checks.append(column > limit)
    return checks[0] if len(checks) == 1 else or_(*checks)


def _stored(value: object) -> object:
    if isinstance(value, Enum):
        return value.value
    return value
