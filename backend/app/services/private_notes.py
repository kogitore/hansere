from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import and_, false, select
from sqlalchemy.orm import Session, joinedload

from app import schemas
from app.models import tables
from app.services import purchase_orders, suppliers
from app.services.transactions import write_transaction

QUERY_FLAG = "private_notes_query"


def _role_name(user: tables.User) -> str:
    return str(user.role)


def _visibility(user: tables.User):
    role = _role_name(user)
    if role == "core":
        return tables.PrivateNote.author_side == "core"
    if role == "satellite" and user.supplier_id is not None:
        return and_(
            tables.PrivateNote.author_side == "satellite",
            tables.PrivateNote.owner_supplier_id == user.supplier_id,
        )
    return false()


def _select_visible(session: Session, user: tables.User):
    return (
        select(tables.PrivateNote).where(_visibility(user)).execution_options(**{QUERY_FLAG: True})
    )


def private_note_out(row: tables.PrivateNote) -> schemas.PrivateNote:
    return schemas.PrivateNote(
        id=row.id,
        body=row.body,
        author_display_name=row.author.display_name,
        created_at=row.created_at,
    )


def _ordered(statement):
    return statement.options(joinedload(tables.PrivateNote.author)).order_by(
        tables.PrivateNote.created_at,
        tables.PrivateNote.id,
    )


def list_for_supplier(
    session: Session,
    user: tables.User,
    supplier_id: int,
) -> list[schemas.PrivateNote]:
    suppliers.get_supplier(session, user, supplier_id)
    statement = _ordered(
        _select_visible(session, user).where(tables.PrivateNote.supplier_id == supplier_id)
    )
    return [private_note_out(row) for row in session.scalars(statement).unique().all()]


def list_for_purchase_order(
    session: Session,
    user: tables.User,
    purchase_order_id: int,
) -> list[schemas.PrivateNote]:
    purchase_orders.visible_purchase_order(session, user, purchase_order_id)
    statement = _ordered(
        _select_visible(session, user).where(
            tables.PrivateNote.purchase_order_id == purchase_order_id
        )
    )
    return [private_note_out(row) for row in session.scalars(statement).unique().all()]


def _insert(
    session: Session,
    user: tables.User,
    *,
    subject_supplier_id: int,
    supplier_id: int | None,
    purchase_order_id: int | None,
    body: str,
) -> schemas.PrivateNote:
    role = _role_name(user)
    row = tables.PrivateNote(
        id=uuid4(),
        author_side=role,
        owner_supplier_id=None if role == "core" else user.supplier_id,
        subject_supplier_id=subject_supplier_id,
        supplier_id=supplier_id,
        purchase_order_id=purchase_order_id,
        author_user_id=user.id,
        body=body,
        created_at=datetime.now(UTC),
    )
    row.author = user
    session.add(row)
    session.flush()
    return private_note_out(row)


def create_for_supplier(
    session: Session,
    user: tables.User,
    supplier_id: int,
    body: str,
) -> schemas.PrivateNote:
    with write_transaction(session):
        suppliers.get_supplier(session, user, supplier_id)
        return _insert(
            session,
            user,
            subject_supplier_id=supplier_id,
            supplier_id=supplier_id,
            purchase_order_id=None,
            body=body,
        )


def create_for_purchase_order(
    session: Session,
    user: tables.User,
    purchase_order_id: int,
    body: str,
) -> schemas.PrivateNote:
    with write_transaction(session):
        po = purchase_orders.visible_purchase_order(
            session,
            user,
            purchase_order_id,
            lock=True,
        )
        return _insert(
            session,
            user,
            subject_supplier_id=po.supplier_id,
            supplier_id=None,
            purchase_order_id=po.id,
            body=body,
        )
