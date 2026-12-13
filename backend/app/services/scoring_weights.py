from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import DomainError, NotFoundError
from app.models import tables
from app.models.enums import ScoringDimension
from app.schemas import Page, ScoringWeightAuditEntry, ScoringWeights, ScoringWeightsUpdate
from app.scoring import baseline_weights, normalize_weights
from app.scoring.constants import DIMENSIONS
from app.services.filters import apply_filters, one_of
from app.services.pagination import page, paginate_rows
from app.services.transactions import write_transaction

_CENT = Decimal("0.01")
_INVALID = "Weights must be non-negative and sum to more than 0"


def get_scoring_weights(session: Session, user: object) -> ScoringWeights:
    del user
    return _weights_out(_load(session))


def update_scoring_weights(
    session: Session,
    user: object,
    payload: ScoringWeightsUpdate,
) -> ScoringWeights:
    incoming = {name: getattr(payload, name) for name in DIMENSIONS}
    total = sum(incoming.values(), Decimal(0))
    if any(amount < 0 for amount in incoming.values()) or total <= 0:
        raise DomainError(422, "invalid_weights", _INVALID)
    return _save(session, user, normalize_weights(incoming))


def reset_scoring_weights(session: Session, user: object) -> ScoringWeights:
    return _save(session, user, baseline_weights())


def list_scoring_weight_audit(
    session: Session,
    user: object,
    dimension: list[ScoringDimension] | None,
    limit: int,
    offset: int,
) -> Page[ScoringWeightAuditEntry]:
    del user
    statement = select(tables.ScoringWeightAudit, tables.User.display_name).join(
        tables.User,
        tables.User.id == tables.ScoringWeightAudit.changed_by_user_id,
    )
    statement = apply_filters(
        statement,
        [one_of(tables.ScoringWeightAudit.dimension, dimension)],
    )
    rows, total = paginate_rows(
        session,
        statement,
        limit=limit,
        offset=offset,
        order_by=(tables.ScoringWeightAudit.changed_at, tables.ScoringWeightAudit.id),
    )
    items = [
        ScoringWeightAuditEntry(
            id=audit.id,
            change_set_id=audit.change_set_id,
            dimension=audit.dimension,
            old_weight=audit.old_weight,
            new_weight=audit.new_weight,
            changed_by_user_id=audit.changed_by_user_id,
            changed_by_display_name=display_name,
            changed_at=audit.changed_at,
        )
        for audit, display_name in rows
    ]
    return page(items, total, limit=limit, offset=offset)


def _load(session: Session) -> list[tables.ScoringWeight]:
    return list(session.scalars(select(tables.ScoringWeight)).all())


def _save(session: Session, user: object, weights: dict[str, Decimal]) -> ScoringWeights:
    actor = _actor(user)
    now = datetime.now(UTC)
    change_set_id = uuid4()
    with write_transaction(session):
        rows = list(
            session.scalars(
                select(tables.ScoringWeight)
                .order_by(tables.ScoringWeight.dimension)
                .with_for_update()
            ).all()
        )
        by_name = {_dimension_name(row.dimension): row for row in rows}
        for name in DIMENSIONS:
            row = by_name[name]
            new_weight = _cents(weights[name])
            old_weight = _cents(row.weight)
            if old_weight != new_weight:
                session.add(
                    tables.ScoringWeightAudit(
                        change_set_id=change_set_id,
                        dimension=ScoringDimension(name),
                        old_weight=old_weight,
                        new_weight=new_weight,
                        changed_by_user_id=actor.id,
                        changed_at=now,
                    )
                )
            row.weight = new_weight
            row.updated_at = now
            row.updated_by_user_id = actor.id
    return _weights_out(rows)


def _weights_out(rows: list[tables.ScoringWeight]) -> ScoringWeights:
    by_name = {_dimension_name(row.dimension): row for row in rows}
    return ScoringWeights(
        quality=by_name["quality"].weight,
        price=by_name["price"].weight,
        on_time=by_name["on_time"].weight,
        fill_rate=by_name["fill_rate"].weight,
        lead_time=by_name["lead_time"].weight,
        lead_time_stability=by_name["lead_time_stability"].weight,
        updated_at=max(row.updated_at for row in rows),
    )


def _cents(value: Decimal) -> Decimal:
    return value.quantize(_CENT, rounding=ROUND_HALF_UP)


def _dimension_name(dimension: object) -> str:
    value = getattr(dimension, "value", dimension)
    return str(value)


def _actor(user: object) -> tables.User:
    if isinstance(user, tables.User):
        return user
    raise NotFoundError("supplier not found")
