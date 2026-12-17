from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import schemas
from app.errors import ConflictError, NotFoundError
from app.models import tables
from app.services.transactions import write_transaction


def list_rejection_reasons(
    session: Session,
    include_inactive: bool,
) -> list[schemas.RejectionReason]:
    statement = select(tables.RejectionReason)
    if not include_inactive:
        statement = statement.where(tables.RejectionReason.is_active.is_(True))
    statement = statement.order_by(
        tables.RejectionReason.sort_order,
        tables.RejectionReason.code,
    )
    return [schemas.RejectionReason.model_validate(row) for row in session.scalars(statement).all()]


def create_rejection_reason(
    session: Session,
    payload: schemas.RejectionReasonCreate,
) -> schemas.RejectionReason:
    with write_transaction(session):
        existing = session.scalar(
            select(tables.RejectionReason.id).where(tables.RejectionReason.code == payload.code)
        )
        if existing is not None:
            raise ConflictError("duplicate_code", "rejection code already exists")
        now = datetime.now(UTC)
        row = tables.RejectionReason(
            code=payload.code,
            name=payload.name,
            requires_note=payload.requires_note,
            is_active=True,
            sort_order=payload.sort_order,
            created_at=now,
            updated_at=now,
        )
        session.add(row)
        session.flush()
        return schemas.RejectionReason.model_validate(row)


def update_rejection_reason(
    session: Session,
    rejection_reason_id: int,
    payload: schemas.RejectionReasonUpdate,
) -> schemas.RejectionReason:
    with write_transaction(session):
        row = session.get(tables.RejectionReason, rejection_reason_id)
        if row is None:
            raise NotFoundError("rejection reason not found")
        if payload.name is not None:
            row.name = payload.name
        if payload.requires_note is not None:
            row.requires_note = payload.requires_note
        if payload.is_active is not None:
            row.is_active = payload.is_active
        if payload.sort_order is not None:
            row.sort_order = payload.sort_order
        row.updated_at = datetime.now(UTC)
        session.flush()
        return schemas.RejectionReason.model_validate(row)


def require_active_reason(
    session: Session,
    rejection_reason_id: int | None,
    note: str | None,
) -> tuple[tables.RejectionReason, str | None]:
    row = None
    if rejection_reason_id is not None:
        row = session.get(tables.RejectionReason, rejection_reason_id)
    if row is None or not row.is_active:
        raise ConflictError(
            "invalid_rejection_reason",
            "rejection reason is missing or inactive",
        )
    trimmed = None if note is None or note.strip() == "" else note.strip()
    if row.requires_note and trimmed is None:
        raise ConflictError(
            "rejection_note_required",
            "this rejection code requires a note",
        )
    return row, trimmed
