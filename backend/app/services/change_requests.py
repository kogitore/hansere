import re
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app import schemas
from app.errors import ConflictError, DomainError, ForbiddenError, NotFoundError
from app.models import tables
from app.models.enums import ChangeField, ChangeRequestStatus, PurchaseOrderStatus, UserRole
from app.services.access import scoped_supplier_id
from app.services.filters import apply_filters, one_of, related_in
from app.services.pagination import page, paginate_scalars
from app.services.presenters import change_request_out, purchase_order_out
from app.services.purchase_orders import visible_purchase_order
from app.services.transactions import write_transaction

_OPEN = (PurchaseOrderStatus.SUBMITTED, PurchaseOrderStatus.PARTIALLY_RECEIVED)
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_INTEGER = re.compile(r"[0-9]+")
_PENDING_INDEX = "ix_po_change_requests_purchase_order_line_id_field"
_MAX_QUANTITY = 2_147_483_647
_MAX_COST = Decimal("9999999999.99")

_REQUEST_OPTIONS = (
    joinedload(tables.PoChangeRequest.purchase_order).joinedload(tables.PurchaseOrder.supplier),
    joinedload(tables.PoChangeRequest.purchase_order_line).joinedload(
        tables.PurchaseOrderLine.product
    ),
)


def confirm_purchase_order_promise(
    session: Session,
    user: tables.User,
    purchase_order_id: int,
    payload: schemas.PromiseConfirmation,
) -> schemas.PurchaseOrder:
    with write_transaction(session):
        po = visible_purchase_order(
            session,
            user,
            purchase_order_id,
            satellite_only=True,
            lock=True,
        )
        if po.status not in _OPEN:
            raise ConflictError("invalid_status", "purchase order cannot be promised")
        locked_lines = session.scalars(
            select(tables.PurchaseOrderLine)
            .where(tables.PurchaseOrderLine.purchase_order_id == po.id)
            .options(joinedload(tables.PurchaseOrderLine.product))
            .with_for_update(of=tables.PurchaseOrderLine)
            .execution_options(populate_existing=True)
        ).all()
        by_id = {line.id: line for line in locked_lines}
        for input_line in payload.lines:
            if input_line.purchase_order_line_id not in by_id:
                raise ConflictError("line_not_on_order", "line is not on this purchase order")
        for input_line in payload.lines:
            if by_id[input_line.purchase_order_line_id].promised_date is not None:
                raise ConflictError("already_promised", "line is already promised")
        now = datetime.now(UTC)
        for input_line in payload.lines:
            row = by_id[input_line.purchase_order_line_id]
            row.promised_date = input_line.promised_date
            row.promised_at = now
        po.updated_at = now
        session.flush()
        return purchase_order_out(po)


def list_change_requests(
    session: Session,
    user: tables.User,
    purchase_order_id: int,
    field: list[ChangeField] | None,
    status: list[ChangeRequestStatus] | None,
    proposed_by_role: list[UserRole] | None,
    supplier_id: list[int] | None,
    limit: int,
    offset: int,
) -> schemas.Page[schemas.ChangeRequest]:
    po = visible_purchase_order(session, user, purchase_order_id)
    statement = (
        select(tables.PoChangeRequest)
        .where(tables.PoChangeRequest.purchase_order_id == po.id)
        .options(*_REQUEST_OPTIONS)
    )
    statement = apply_filters(
        statement,
        [
            one_of(tables.PoChangeRequest.field, field),
            one_of(tables.PoChangeRequest.status, status),
            one_of(tables.PoChangeRequest.proposed_by_role, proposed_by_role),
            related_in(
                tables.PoChangeRequest.purchase_order.has,
                tables.PurchaseOrder.supplier_id,
                supplier_id,
            ),
        ],
    )
    rows, total = paginate_scalars(
        session,
        statement,
        limit=limit,
        offset=offset,
        order_by=(tables.PoChangeRequest.id,),
    )
    return page([change_request_out(row) for row in rows], total, limit=limit, offset=offset)


def create_change_request(
    session: Session,
    user: tables.User,
    purchase_order_id: int,
    payload: schemas.ChangeRequestCreate,
) -> schemas.ChangeRequest:
    with write_transaction(session):
        po = visible_purchase_order(session, user, purchase_order_id, lock=True)
        if po.status not in _OPEN:
            raise ConflictError("invalid_status", "purchase order cannot be changed")
        line = _line_on_order(session, po.id, payload.purchase_order_line_id)
        old_value = _old_value(line, payload.field)
        parsed = _parse_new_value(payload.field, payload.new_value, line.quantity_received)
        _reject_pending(session, line.id, payload.field)
        now = datetime.now(UTC)
        row = tables.PoChangeRequest(
            purchase_order=po,
            purchase_order_line=line,
            field=payload.field,
            old_value=old_value,
            new_value=_canonical(payload.field, parsed),
            reason=payload.reason,
            proposed_by_role=user.role,
            proposed_by=user,
            status=ChangeRequestStatus.PENDING,
            created_at=now,
            updated_at=now,
        )
        session.add(row)
        try:
            session.flush()
        except IntegrityError as exc:
            if _constraint_name(exc) != _PENDING_INDEX:
                raise
            raise ConflictError(
                "pending_change_exists",
                "a pending change request already exists for this line and field",
            ) from exc
        return change_request_out(row)


def accept_change_request(
    session: Session,
    user: tables.User,
    change_request_id: int,
    payload: schemas.ChangeDecision,
) -> schemas.ChangeRequest:
    with write_transaction(session):
        row = _visible_change_request(session, user, change_request_id, lock=True)
        _require_other_role(user, row.proposed_by_role)
        _require_pending(row)
        line = _locked_line(session, row)
        parsed = _parse_new_value(row.field, row.new_value, line.quantity_received)
        now = datetime.now(UTC)
        _apply(line, row.field, parsed, now)
        _decide(row, user, ChangeRequestStatus.ACCEPTED, payload.note, now)
        session.flush()
        return change_request_out(row)


def reject_change_request(
    session: Session,
    user: tables.User,
    change_request_id: int,
    payload: schemas.ChangeDecision,
) -> schemas.ChangeRequest:
    with write_transaction(session):
        row = _visible_change_request(session, user, change_request_id, lock=True)
        _require_other_role(user, row.proposed_by_role)
        _require_pending(row)
        now = datetime.now(UTC)
        _decide(row, user, ChangeRequestStatus.REJECTED, payload.note, now)
        session.flush()
        return change_request_out(row)


def withdraw_change_request(
    session: Session,
    user: tables.User,
    change_request_id: int,
) -> schemas.ChangeRequest:
    with write_transaction(session):
        row = _visible_change_request(session, user, change_request_id, lock=True)
        if str(user.role) != str(row.proposed_by_role):
            raise ForbiddenError("Only the proposing role can withdraw this change request")
        _require_pending(row)
        row.status = ChangeRequestStatus.WITHDRAWN
        row.updated_at = datetime.now(UTC)
        session.flush()
        return change_request_out(row)


def _visible_change_request(
    session: Session,
    user: tables.User,
    change_request_id: int,
    *,
    lock: bool,
) -> tables.PoChangeRequest:
    statement = (
        select(tables.PoChangeRequest)
        .where(tables.PoChangeRequest.id == change_request_id)
        .options(*_REQUEST_OPTIONS)
    )
    scope = scoped_supplier_id(user)
    if scope is not None:
        statement = statement.where(
            tables.PoChangeRequest.purchase_order.has(tables.PurchaseOrder.supplier_id == scope)
        )
    if lock:
        statement = statement.with_for_update(of=tables.PoChangeRequest).execution_options(
            populate_existing=True
        )
    row = session.scalar(statement)
    if row is None:
        raise NotFoundError("change request not found")
    return row


def _line_on_order(
    session: Session,
    purchase_order_id: int,
    purchase_order_line_id: int,
) -> tables.PurchaseOrderLine:
    line = session.scalar(
        select(tables.PurchaseOrderLine)
        .where(
            tables.PurchaseOrderLine.id == purchase_order_line_id,
            tables.PurchaseOrderLine.purchase_order_id == purchase_order_id,
        )
        .options(joinedload(tables.PurchaseOrderLine.product))
        .with_for_update(of=tables.PurchaseOrderLine)
        .execution_options(populate_existing=True)
    )
    if line is None:
        raise ConflictError("line_not_on_order", "line is not on this purchase order")
    return line


def _locked_line(session: Session, row: tables.PoChangeRequest) -> tables.PurchaseOrderLine:
    if row.purchase_order_line_id is None:
        raise NotFoundError("change request not found")
    line = session.scalar(
        select(tables.PurchaseOrderLine)
        .where(tables.PurchaseOrderLine.id == row.purchase_order_line_id)
        .options(joinedload(tables.PurchaseOrderLine.product))
        .with_for_update(of=tables.PurchaseOrderLine)
        .execution_options(populate_existing=True)
    )
    if line is None:
        raise NotFoundError("change request not found")
    return line


def _old_value(line: tables.PurchaseOrderLine, field: ChangeField) -> str:
    if field == ChangeField.PROMISED_DATE:
        if line.promised_date is None:
            raise ConflictError("invalid_status", "promised date is not set")
        return line.promised_date.isoformat()
    if field == ChangeField.QUANTITY_ORDERED:
        return str(line.quantity_ordered)
    return schemas.serialize_money(line.unit_cost)


def _parse_new_value(
    field: ChangeField,
    raw: str,
    quantity_received: int,
) -> date | int | Decimal:
    if field == ChangeField.PROMISED_DATE:
        return _parse_date(raw)
    if field == ChangeField.QUANTITY_ORDERED:
        parsed = _parse_quantity(raw)
        if parsed < quantity_received:
            raise _invalid_value()
        return parsed
    return _parse_cost(raw)


def _canonical(field: ChangeField, parsed: date | int | Decimal) -> str:
    if field == ChangeField.PROMISED_DATE:
        return parsed.isoformat() if isinstance(parsed, date) else _invalid_text()
    if field == ChangeField.QUANTITY_ORDERED:
        return str(parsed) if isinstance(parsed, int) else _invalid_text()
    if isinstance(parsed, Decimal):
        return schemas.serialize_money(parsed)
    return _invalid_text()


def _apply(
    line: tables.PurchaseOrderLine,
    field: ChangeField,
    parsed: date | int | Decimal,
    now: datetime,
) -> None:
    if field == ChangeField.PROMISED_DATE and isinstance(parsed, date):
        line.promised_date = parsed
        line.promised_at = now
        return
    if field == ChangeField.QUANTITY_ORDERED and isinstance(parsed, int):
        line.quantity_ordered = parsed
        return
    if field == ChangeField.UNIT_COST and isinstance(parsed, Decimal):
        line.unit_cost = parsed
        return
    raise _invalid_value()


def _parse_date(raw: str) -> date:
    if _DATE.fullmatch(raw) is None:
        raise _invalid_value()
    try:
        return date.fromisoformat(raw)
    except ValueError:
        raise _invalid_value() from None


def _parse_quantity(raw: str) -> int:
    if _INTEGER.fullmatch(raw) is None:
        raise _invalid_value()
    parsed = int(raw)
    if parsed <= 0 or parsed > _MAX_QUANTITY:
        raise _invalid_value()
    return parsed


def _parse_cost(raw: str) -> Decimal:
    try:
        parsed = schemas.parse_money(raw)
    except ValueError:
        raise _invalid_value() from None
    if parsed < 0 or parsed > _MAX_COST:
        raise _invalid_value()
    if parsed == 0:
        return Decimal(0)
    return parsed


def _reject_pending(session: Session, line_id: int, field: ChangeField) -> None:
    pending = session.scalar(
        select(tables.PoChangeRequest.id).where(
            tables.PoChangeRequest.purchase_order_line_id == line_id,
            tables.PoChangeRequest.field == field.value,
            tables.PoChangeRequest.status == ChangeRequestStatus.PENDING.value,
        )
    )
    if pending is not None:
        raise ConflictError(
            "pending_change_exists",
            "a pending change request already exists for this line and field",
        )


def _require_other_role(user: tables.User, proposed_by_role: object) -> None:
    if str(user.role) == str(proposed_by_role):
        raise ForbiddenError("The proposing role cannot decide this change request")


def _require_pending(row: tables.PoChangeRequest) -> None:
    if row.status != ChangeRequestStatus.PENDING:
        raise ConflictError("invalid_status", "change request cannot be decided")


def _decide(
    row: tables.PoChangeRequest,
    user: tables.User,
    status: ChangeRequestStatus,
    note: str | None,
    now: datetime,
) -> None:
    row.status = status
    row.decided_by_user_id = user.id
    row.decided_at = now
    row.decision_note = note
    row.updated_at = now


def _invalid_value() -> DomainError:
    return DomainError(422, "invalid_new_value", "new value is invalid")


def _invalid_text() -> str:
    raise _invalid_value()


def _constraint_name(exc: IntegrityError) -> str:
    origin = exc.orig
    diag = getattr(origin, "diag", None)
    name = getattr(diag, "constraint_name", None)
    return name if isinstance(name, str) else ""
