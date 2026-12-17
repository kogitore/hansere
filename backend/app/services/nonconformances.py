from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app import schemas
from app.errors import ConflictError, ForbiddenError, NotFoundError
from app.models import tables
from app.models.enums import NonconformanceStatus
from app.services.access import is_satellite, scoped_supplier_id
from app.services.filters import apply_filters, one_of, related_in
from app.services.numbering import format_ncr_number, temporary_document_number
from app.services.pagination import page, paginate_scalars
from app.services.presenters import nonconformance_out
from app.services.rejection_reasons import require_active_reason
from app.services.transactions import write_transaction

_NCR_OPTIONS = (
    joinedload(tables.Nonconformance.supplier),
    joinedload(tables.Nonconformance.goods_receipt_line).joinedload(
        tables.GoodsReceiptLine.product
    ),
    joinedload(tables.Nonconformance.goods_receipt_line)
    .joinedload(tables.GoodsReceiptLine.goods_receipt)
    .joinedload(tables.GoodsReceipt.purchase_order),
    joinedload(tables.Nonconformance.rejection_reason),
)


def list_nonconformances(
    session: Session,
    user: tables.User,
    status: list[schemas.NonconformanceStatus] | None,
    supplier_id: list[int] | None,
    product_id: list[int] | None,
    limit: int,
    offset: int,
) -> schemas.Page[schemas.Nonconformance]:
    statement = select(tables.Nonconformance).options(*_NCR_OPTIONS)
    scope = scoped_supplier_id(user)
    if scope is not None:
        statement = statement.where(tables.Nonconformance.supplier_id == scope)
    statement = apply_filters(
        statement,
        [
            one_of(tables.Nonconformance.status, status),
            one_of(tables.Nonconformance.supplier_id, supplier_id),
            related_in(
                tables.Nonconformance.goods_receipt_line.has,
                tables.GoodsReceiptLine.product_id,
                product_id,
            ),
        ],
    )
    rows, total = paginate_scalars(
        session,
        statement,
        limit=limit,
        offset=offset,
        order_by=(tables.Nonconformance.id.desc(),),
    )
    return page([nonconformance_out(row) for row in rows], total, limit=limit, offset=offset)


def create_nonconformance(
    session: Session,
    user: tables.User,
    payload: schemas.NonconformanceCreate,
) -> schemas.Nonconformance:
    with write_transaction(session):
        line = session.scalar(
            select(tables.GoodsReceiptLine)
            .where(tables.GoodsReceiptLine.id == payload.goods_receipt_line_id)
            .options(
                joinedload(tables.GoodsReceiptLine.product),
                joinedload(tables.GoodsReceiptLine.goods_receipt)
                .joinedload(tables.GoodsReceipt.purchase_order)
                .joinedload(tables.PurchaseOrder.supplier),
            )
            .with_for_update(of=tables.GoodsReceiptLine)
        )
        if line is None:
            raise NotFoundError("goods receipt line not found")
        recorded = session.scalar(
            select(func.coalesce(func.sum(tables.Nonconformance.quantity), 0)).where(
                tables.Nonconformance.goods_receipt_line_id == line.id
            )
        )
        reason, note = require_active_reason(
            session,
            payload.rejection_reason_id,
            payload.note,
        )
        if payload.quantity + int(recorded or 0) > line.quantity_rejected:
            raise ConflictError(
                "exceeds_rejected",
                "nonconformance quantity exceeds the rejected quantity",
            )
        now = datetime.now(UTC)
        row = insert_nonconformance(
            session,
            goods_receipt_line=line,
            supplier=line.goods_receipt.purchase_order.supplier,
            quantity=payload.quantity,
            reason=note,
            rejection_reason_id=reason.id,
            created_by_user_id=user.id,
            now=now,
        )
        return nonconformance_out(row)


def respond_nonconformance(
    session: Session,
    user: tables.User,
    nonconformance_id: int,
    payload: schemas.NonconformanceResponse,
) -> schemas.Nonconformance:
    with write_transaction(session):
        row = _visible_nonconformance(session, user, nonconformance_id, lock=True)
        if not is_satellite(user):
            raise ForbiddenError("Satellite role required")
        if row.status != NonconformanceStatus.OPEN:
            raise ConflictError("invalid_status", "nonconformance cannot be answered")
        now = datetime.now(UTC)
        row.supplier_response = payload.response
        row.responded_at = now
        row.status = NonconformanceStatus.RESPONDED
        row.updated_at = now
        session.flush()
        return nonconformance_out(row)


def close_nonconformance(
    session: Session,
    user: tables.User,
    nonconformance_id: int,
) -> schemas.Nonconformance:
    with write_transaction(session):
        row = session.scalar(
            select(tables.Nonconformance)
            .where(tables.Nonconformance.id == nonconformance_id)
            .options(*_NCR_OPTIONS)
            .with_for_update(of=tables.Nonconformance)
            .execution_options(populate_existing=True)
        )
        if row is None:
            raise NotFoundError("nonconformance not found")
        if row.status != NonconformanceStatus.RESPONDED:
            raise ConflictError("invalid_status", "nonconformance cannot be closed")
        now = datetime.now(UTC)
        row.status = NonconformanceStatus.CLOSED
        row.closed_at = now
        row.updated_at = now
        session.flush()
        return nonconformance_out(row)


def insert_nonconformance(
    session: Session,
    *,
    goods_receipt_line: tables.GoodsReceiptLine,
    supplier: tables.Supplier,
    quantity: int,
    reason: str | None,
    created_by_user_id: int,
    now: datetime,
    rejection_reason_id: int | None = None,
) -> tables.Nonconformance:
    row = tables.Nonconformance(
        ncr_number=temporary_document_number(),
        goods_receipt_line=goods_receipt_line,
        supplier=supplier,
        quantity=quantity,
        rejection_reason_id=rejection_reason_id,
        reason=reason,
        status=NonconformanceStatus.OPEN,
        created_by_user_id=created_by_user_id,
        created_at=now,
        updated_at=now,
    )
    session.add(row)
    session.flush()
    row.ncr_number = format_ncr_number(row.id, now)
    return row


def _visible_nonconformance(
    session: Session,
    user: tables.User,
    nonconformance_id: int,
    *,
    lock: bool,
) -> tables.Nonconformance:
    statement = (
        select(tables.Nonconformance)
        .where(tables.Nonconformance.id == nonconformance_id)
        .options(*_NCR_OPTIONS)
    )
    scope = scoped_supplier_id(user)
    if scope is not None:
        statement = statement.where(tables.Nonconformance.supplier_id == scope)
    if lock:
        statement = statement.with_for_update(of=tables.Nonconformance).execution_options(
            populate_existing=True
        )
    row = session.scalar(statement)
    if row is None:
        raise NotFoundError("nonconformance not found")
    return row
