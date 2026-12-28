from collections.abc import Callable
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session, contains_eager, joinedload

from app.errors import NotFoundError
from app.models import tables
from app.models.enums import ScoringDimension
from app.schemas import (
    ComparisonBest,
    Scorecard,
    ScorecardDimension,
    SupplierComparison,
    SupplierComparisonRow,
)
from app.services.as_of import check_as_of
from app.services.lead_times import resolve_lead_time
from app.services.scorecards import _score, _scorecard

_TAIPEI = ZoneInfo("Asia/Taipei")


def compare_product_suppliers(
    session: Session,
    user: object,
    product_id: int,
    as_of: date | None,
) -> SupplierComparison:
    day = _as_of(as_of)
    product = session.get(tables.Product, product_id)
    if product is None:
        raise NotFoundError("product not found")
    default_method = session.scalar(
        select(tables.ShippingMethod).where(
            tables.ShippingMethod.is_active.is_(True),
            tables.ShippingMethod.is_default.is_(True),
        )
    )
    cards = {card.supplier_id: _scorecard(card, hide_rank=False) for card in _score(session, day)}
    rows: list[SupplierComparisonRow] = []
    for approval in _approvals(session, product_id):
        card = cards.get(approval.supplier_id)
        if card is None:
            raise NotFoundError("supplier not found")
        stability = _stability(card)
        quoted = resolve_lead_time(
            approval.supplier,
            approval.product_id,
            approval.shipping_method_id,
        ).days
        method = approval.shipping_method
        if method is None:
            method = default_method
        if method is None:
            transit = None
            method_id = None
            method_name = None
        else:
            transit = method.transit_days_min
            method_id = method.id
            method_name = method.name
        fastest_delivery = None if transit is None else quoted + transit
        earliest = None if transit is None else day + timedelta(days=quoted + transit)
        rows.append(
            SupplierComparisonRow(
                supplier_id=approval.supplier_id,
                supplier_code=approval.supplier.code,
                supplier_name=approval.supplier.name,
                shipping_method_id=method_id,
                shipping_method_name=method_name,
                unit_price=approval.unit_price,
                landed_unit_price=approval.unit_price,
                fastest_transit_days=transit,
                quoted_lead_time_days=quoted,
                fastest_delivery_days=fastest_delivery,
                earliest_delivery_date=earliest,
                stability_score=stability.score,
                composite=card.composite,
                min_order_qty=approval.min_order_qty,
                history_sample_size=stability.sample_size,
            )
        )
    return SupplierComparison(
        product_id=product.id,
        product_sku=product.sku,
        product_name=product.name,
        as_of=day,
        rows=rows,
        best=_best(rows),
    )


def _as_of(as_of: date | None) -> date:
    day = datetime.now(_TAIPEI).date() if as_of is None else as_of
    return check_as_of(day)


def _approvals(session: Session, product_id: int) -> list[tables.ApprovedSupplier]:
    statement = (
        select(tables.ApprovedSupplier)
        .join(tables.Supplier, tables.Supplier.id == tables.ApprovedSupplier.supplier_id)
        .where(
            tables.ApprovedSupplier.product_id == product_id,
            tables.ApprovedSupplier.is_active.is_(True),
            tables.Supplier.is_active.is_(True),
        )
        .options(
            contains_eager(tables.ApprovedSupplier.supplier).selectinload(
                tables.Supplier.lead_times
            ),
            joinedload(tables.ApprovedSupplier.shipping_method),
        )
        .order_by(tables.Supplier.code)
    )
    return list(session.scalars(statement).all())


def _stability(card: Scorecard) -> ScorecardDimension:
    for item in card.dimensions:
        if item.dimension == ScoringDimension.LEAD_TIME_STABILITY:
            return item
    raise NotFoundError("supplier not found")


def _best(rows: list[SupplierComparisonRow]) -> ComparisonBest:
    return ComparisonBest(
        unit_price=_winners(rows, lambda row: row.unit_price, low=True),
        landed_unit_price=_winners(rows, lambda row: row.landed_unit_price, low=True),
        fastest_transit_days=_winners(rows, lambda row: row.fastest_transit_days, low=True),
        quoted_lead_time_days=_winners(rows, lambda row: row.quoted_lead_time_days, low=True),
        fastest_delivery_days=_winners(rows, lambda row: row.fastest_delivery_days, low=True),
        earliest_delivery_date=_winners(rows, lambda row: row.earliest_delivery_date, low=True),
        stability_score=_winners(rows, lambda row: row.stability_score, low=False),
        composite=_winners(rows, lambda row: row.composite, low=False),
    )


def _winners(
    rows: list[SupplierComparisonRow],
    value: Callable[[SupplierComparisonRow], object],
    *,
    low: bool,
) -> list[int]:
    present = [(row.supplier_id, value(row)) for row in rows if value(row) is not None]
    if not present:
        return []
    chosen = min(item for _, item in present) if low else max(item for _, item in present)
    return sorted(supplier_id for supplier_id, item in present if item == chosen)
