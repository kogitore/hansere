from collections.abc import Sequence
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session
from sqlalchemy.sql import Select

from app.schemas import Page


def paginate_scalars(
    session: Session,
    statement: Select[Any],
    *,
    limit: int,
    offset: int,
    order_by: Sequence[Any],
) -> tuple[list[Any], int]:
    total = _count(session, statement)
    window = _window(statement, limit=limit, offset=offset, order_by=order_by)
    rows = session.scalars(window).unique().all()
    return list(rows), total


def paginate_rows(
    session: Session,
    statement: Select[Any],
    *,
    limit: int,
    offset: int,
    order_by: Sequence[Any],
) -> tuple[list[Any], int]:
    total = _count(session, statement)
    rows = session.execute(_window(statement, limit=limit, offset=offset, order_by=order_by)).all()
    return list(rows), total


def paginate_sequence[T](items: Sequence[T], *, limit: int, offset: int) -> tuple[list[T], int]:
    total = len(items)
    return list(items[offset : offset + limit]), total


def page[T](items: list[T], total: int, *, limit: int, offset: int) -> Page[T]:
    return Page(items=items, total=total, limit=limit, offset=offset)


def _count(session: Session, statement: Select[Any]) -> int:
    copied = statement.order_by(None)._generate()
    copied._with_options = ()
    total = session.scalar(select(func.count()).select_from(copied.subquery()))
    return int(total or 0)


def _window(
    statement: Select[Any],
    *,
    limit: int,
    offset: int,
    order_by: Sequence[Any],
) -> Select[Any]:
    ordered = statement.order_by(None).order_by(*order_by).limit(limit)
    return ordered.offset(offset)
