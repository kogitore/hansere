from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import schemas
from app.errors import NotFoundError
from app.models import tables
from app.models.enums import InspectionMode, ReceivingMode, ScoringDimension
from app.scoring.constants import SHRINKAGE_K
from app.services import scorecards
from app.services.presenters import taipei_today
from app.services.transactions import write_transaction

_TAIPEI = ZoneInfo("Asia/Taipei")
_RANK = {
    InspectionMode.FULL: 3,
    InspectionMode.SAMPLING: 2,
    InspectionMode.SKIP: 1,
}


@dataclass(frozen=True)
class Stability:
    score: Decimal
    sample_size: int


@dataclass(frozen=True)
class ResolvedMode:
    mode: InspectionMode
    configured_mode: ReceivingMode
    source: str
    reason: str | None


def resolve_mode(
    supplier_mode: ReceivingMode | None,
    company_mode: ReceivingMode,
    threshold: Decimal,
    stability: Stability | None,
    first_receipt_date: date | None,
    today: date,
    new_supplier_days: int,
) -> ResolvedMode:
    supplier = None if supplier_mode is None else ReceivingMode(supplier_mode)
    company = ReceivingMode(company_mode)
    source = "supplier" if supplier is not None else "company"
    configured = company if supplier is None else supplier
    if configured != ReceivingMode.AUTO:
        return ResolvedMode(
            mode=InspectionMode(configured),
            configured_mode=configured,
            source=source,
            reason=None,
        )
    if first_receipt_date is None or (today - first_receipt_date).days < new_supplier_days:
        return ResolvedMode(
            mode=InspectionMode.FULL,
            configured_mode=ReceivingMode.AUTO,
            source=source,
            reason="new_supplier",
        )
    if stability is None or stability.sample_size < SHRINKAGE_K:
        return ResolvedMode(
            mode=InspectionMode.FULL,
            configured_mode=ReceivingMode.AUTO,
            source=source,
            reason="insufficient_data",
        )
    if stability.score >= threshold:
        return ResolvedMode(
            mode=InspectionMode.SKIP,
            configured_mode=ReceivingMode.AUTO,
            source=source,
            reason="score_at_or_above",
        )
    return ResolvedMode(
        mode=InspectionMode.FULL,
        configured_mode=ReceivingMode.AUTO,
        source=source,
        reason="score_below",
    )


def mode_is_allowed(requested: InspectionMode, resolved: InspectionMode) -> bool:
    return _RANK[requested] >= _RANK[resolved]


def load_settings(session: Session) -> tables.ReceivingSettings:
    row = session.get(tables.ReceivingSettings, 1)
    if row is None:
        raise NotFoundError("receiving settings not found")
    return row


def first_receipt_on(session: Session, supplier_id: int) -> date | None:
    moment = session.scalar(
        select(func.min(tables.GoodsReceipt.received_at))
        .join(
            tables.PurchaseOrder,
            tables.PurchaseOrder.id == tables.GoodsReceipt.purchase_order_id,
        )
        .where(tables.PurchaseOrder.supplier_id == supplier_id)
    )
    if moment is None:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return moment.astimezone(_TAIPEI).date()


def stability_for(
    session: Session,
    user: tables.User,
    supplier_id: int,
    today: date,
) -> Stability | None:
    try:
        card = scorecards.get_scorecard(session, user, supplier_id, today)
    except NotFoundError:
        return None
    for dimension in card.dimensions:
        if dimension.dimension == ScoringDimension.LEAD_TIME_STABILITY:
            return Stability(score=dimension.score, sample_size=dimension.sample_size)
    return None


def settings_out(row: tables.ReceivingSettings) -> schemas.ReceivingSettings:
    return schemas.ReceivingSettings(
        default_mode=row.default_mode,
        auto_skip_threshold=row.auto_skip_threshold,
        sample_percent=row.sample_percent,
        new_supplier_days=row.new_supplier_days,
        updated_at=row.updated_at,
    )


def get_settings(session: Session, user: tables.User) -> schemas.ReceivingSettings:
    del user
    return settings_out(load_settings(session))


def update_settings(
    session: Session,
    user: tables.User,
    payload: schemas.ReceivingSettingsUpdate,
) -> schemas.ReceivingSettings:
    with write_transaction(session):
        row = session.scalar(
            select(tables.ReceivingSettings)
            .where(tables.ReceivingSettings.id == 1)
            .with_for_update()
        )
        if row is None:
            raise NotFoundError("receiving settings not found")
        row.default_mode = payload.default_mode
        row.auto_skip_threshold = payload.auto_skip_threshold
        row.sample_percent = payload.sample_percent
        row.new_supplier_days = payload.new_supplier_days
        row.updated_by_user_id = user.id
        row.updated_at = datetime.now(UTC)
        session.flush()
        return settings_out(row)


def resolved_for_supplier(
    session: Session,
    user: tables.User,
    supplier: tables.Supplier,
    settings: tables.ReceivingSettings | None = None,
) -> schemas.ResolvedReceivingMode:
    current = settings if settings is not None else load_settings(session)
    today = taipei_today()
    stability = stability_for(session, user, supplier.id, today)
    resolved = resolve_mode(
        supplier.receiving_mode,
        current.default_mode,
        current.auto_skip_threshold,
        stability,
        first_receipt_on(session, supplier.id),
        today,
        current.new_supplier_days,
    )
    return schemas.ResolvedReceivingMode(
        mode=resolved.mode,
        configured_mode=resolved.configured_mode,
        source=schemas.ReceivingModeSource(resolved.source),
        reason=None if resolved.reason is None else schemas.ReceivingModeReason(resolved.reason),
        stability_score=None if stability is None else stability.score,
        stability_sample_size=0 if stability is None else stability.sample_size,
        threshold=current.auto_skip_threshold,
        sample_percent=current.sample_percent,
    )


def resolved_mode_for_supplier(
    session: Session,
    user: tables.User,
    supplier_id: int,
) -> InspectionMode:
    settings = load_settings(session)
    supplier_mode = session.scalar(
        select(tables.Supplier.receiving_mode).where(tables.Supplier.id == supplier_id)
    )
    configured = settings.default_mode if supplier_mode is None else supplier_mode
    today = taipei_today()
    stability = None
    first = None
    if configured == ReceivingMode.AUTO:
        stability = stability_for(session, user, supplier_id, today)
        first = first_receipt_on(session, supplier_id)
    return resolve_mode(
        supplier_mode,
        settings.default_mode,
        settings.auto_skip_threshold,
        stability,
        first,
        today,
        settings.new_supplier_days,
    ).mode


def supplier_mode_out(
    session: Session,
    user: tables.User,
    supplier: tables.Supplier,
    settings: tables.ReceivingSettings | None = None,
) -> schemas.SupplierReceivingMode:
    return schemas.SupplierReceivingMode(
        supplier_id=supplier.id,
        supplier_code=supplier.code,
        supplier_name=supplier.name,
        override_mode=supplier.receiving_mode,
        resolved=resolved_for_supplier(session, user, supplier, settings),
    )


def list_supplier_modes(
    session: Session,
    user: tables.User,
) -> list[schemas.SupplierReceivingMode]:
    settings = load_settings(session)
    rows = session.scalars(select(tables.Supplier).order_by(tables.Supplier.code)).all()
    return [supplier_mode_out(session, user, row, settings) for row in rows]


def set_supplier_mode(
    session: Session,
    user: tables.User,
    supplier_id: int,
    mode: ReceivingMode | None,
) -> schemas.SupplierReceivingMode:
    with write_transaction(session):
        supplier = session.scalar(
            select(tables.Supplier).where(tables.Supplier.id == supplier_id).with_for_update()
        )
        if supplier is None:
            raise NotFoundError("supplier not found")
        supplier.receiving_mode = mode
        supplier.updated_at = datetime.now(UTC)
        session.flush()
        return supplier_mode_out(session, user, supplier)


def resolved_for_purchase_order(
    session: Session,
    user: tables.User,
    purchase_order_id: int,
) -> schemas.ResolvedReceivingMode:
    purchase_order = session.get(tables.PurchaseOrder, purchase_order_id)
    if purchase_order is None:
        raise NotFoundError("purchase order not found")
    supplier = session.get(tables.Supplier, purchase_order.supplier_id)
    if supplier is None:
        raise NotFoundError("supplier not found")
    return resolved_for_supplier(session, user, supplier)
