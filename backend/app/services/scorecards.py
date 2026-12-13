from datetime import UTC, date, datetime
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.errors import NotFoundError
from app.models import tables
from app.models.enums import PurchaseOrderStatus, ScoringDimension
from app.schemas import Page, Scorecard, ScorecardDimension
from app.scoring import LineRecord, ReceiptRecord, ScoreRequest, SupplierRecord, score
from app.scoring.types import DimensionScore, SupplierScore
from app.services.access import is_satellite
from app.services.eta import line_due_date
from app.services.filters import choice_check, flag_check, restrict
from app.services.pagination import page, paginate_sequence

_TAIPEI = ZoneInfo("Asia/Taipei")
_FOUR = Decimal("0.0001")
_CENT = Decimal("0.01")


def list_scorecards(
    session: Session,
    user: object,
    as_of: date | None,
    supplier_id: list[int] | None,
    low_confidence: bool | None,
    limit: int,
    offset: int,
) -> Page[Scorecard]:
    del user
    matched = ranked_scorecards(session, as_of, supplier_id, low_confidence)
    items, total = paginate_sequence(matched, limit=limit, offset=offset)
    return page(items, total, limit=limit, offset=offset)


def ranked_scorecards(
    session: Session,
    as_of: date | None,
    supplier_id: list[int] | None,
    low_confidence: bool | None,
) -> list[Scorecard]:
    ranked = [
        _scorecard(card, hide_rank=False)
        for card in _score(session, as_of)
        if card.rank is not None
    ]
    ranked.sort(key=lambda card: (card.rank if card.rank is not None else 0, card.supplier_id))
    return restrict(
        ranked,
        [
            choice_check(lambda card: card.supplier_id, supplier_id),
            flag_check(lambda card: card.low_confidence, low_confidence),
        ],
    )


def get_scorecard(
    session: Session,
    user: object,
    supplier_id: int,
    as_of: date | None,
) -> Scorecard:
    actor = _actor(user)
    found = next(
        (card for card in _score(session, as_of) if card.supplier_id == supplier_id),
        None,
    )
    satellite = is_satellite(actor)
    if found is None or (satellite and actor.supplier_id != supplier_id):
        raise NotFoundError("supplier not found")
    return _scorecard(found, hide_rank=satellite)


def _actor(user: object) -> tables.User:
    if isinstance(user, tables.User):
        return user
    raise NotFoundError("supplier not found")


def _score(session: Session, as_of: date | None) -> tuple[SupplierScore, ...]:
    day = datetime.now(_TAIPEI).date() if as_of is None else as_of
    suppliers = tuple(session.scalars(select(tables.Supplier)).all())
    purchase_orders = tuple(
        session.scalars(
            select(tables.PurchaseOrder).options(
                joinedload(tables.PurchaseOrder.supplier),
                joinedload(tables.PurchaseOrder.shipping_method),
                selectinload(tables.PurchaseOrder.lines),
                selectinload(tables.PurchaseOrder.receipts).selectinload(tables.GoodsReceipt.lines),
            )
        ).all()
    )
    receipts: list[ReceiptRecord] = []
    lines: list[LineRecord] = []
    for purchase_order in purchase_orders:
        order_receipts, order_lines = _events(purchase_order)
        receipts.extend(order_receipts)
        lines.extend(order_lines)
    ordered = {purchase_order.supplier_id for purchase_order in purchase_orders}
    weights = {
        _dimension_name(row.dimension): row.weight
        for row in session.scalars(select(tables.ScoringWeight)).all()
    }
    return score(
        ScoreRequest(
            as_of=day,
            suppliers=tuple(
                SupplierRecord(
                    supplier_id=row.id,
                    supplier_code=row.code,
                    supplier_name=row.name,
                    is_active=row.is_active,
                    has_purchase_order=row.id in ordered,
                )
                for row in suppliers
            ),
            receipts=tuple(receipts),
            lines=tuple(lines),
            weights=weights,
        )
    )


def _events(po: tables.PurchaseOrder) -> tuple[list[ReceiptRecord], list[LineRecord]]:
    if po.status == PurchaseOrderStatus.CANCELLED:
        return [], []
    supplier = po.supplier
    submitted_at = po.submitted_at
    submitted_date = None if submitted_at is None else _taipei_date(submitted_at)
    lines_by_id = {line.id: line for line in po.lines}
    due_by_line = {line.id: line_due_date(po, line) for line in po.lines}
    accepted_by_line: dict[int, list[tuple[date, int]]] = {}
    receipts: list[ReceiptRecord] = []
    for receipt in po.receipts:
        receipt_day = _taipei_date(receipt.received_at)
        for item in receipt.lines:
            line = lines_by_id.get(item.purchase_order_line_id)
            if line is None:
                continue
            accepted = item.quantity - item.quantity_rejected
            accepted_by_line.setdefault(line.id, []).append((receipt.delivered_date, accepted))
            if submitted_date is None:
                continue
            receipts.append(
                ReceiptRecord(
                    supplier_id=supplier.id,
                    supplier_code=supplier.code,
                    supplier_name=supplier.name,
                    product_id=item.product_id,
                    line_id=line.id,
                    quantity=item.quantity,
                    quantity_rejected=item.quantity_rejected,
                    receipt_date=receipt_day,
                    delivery_date=receipt.delivered_date,
                    submitted_date=submitted_date,
                    unit_cost=line.unit_cost,
                    due_date=due_by_line[line.id],
                )
            )
    return receipts, [
        LineRecord(
            supplier_id=supplier.id,
            supplier_code=supplier.code,
            supplier_name=supplier.name,
            product_id=line.product_id,
            line_id=line.id,
            ordered_quantity=line.quantity_ordered,
            due_date=due_by_line[line.id],
            receipts=tuple(accepted_by_line.get(line.id, ())),
        )
        for line in po.lines
    ]


def _taipei_date(moment: datetime) -> date:
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return moment.astimezone(_TAIPEI).date()


def _scorecard(card: SupplierScore, *, hide_rank: bool) -> Scorecard:
    return Scorecard(
        supplier_id=card.supplier_id,
        supplier_code=card.supplier_code,
        supplier_name=card.supplier_name,
        as_of=card.as_of,
        window_start=card.window_start,
        composite=card.composite,
        rank=None if hide_rank else card.rank,
        low_confidence=card.low_confidence,
        dimensions=[_dimension(item) for item in card.dimensions],
    )


def _dimension(item: DimensionScore) -> ScorecardDimension:
    raw = item.raw
    visible = None if raw is None else raw.quantize(_FOUR, rounding=ROUND_HALF_UP)
    return ScorecardDimension(
        dimension=ScoringDimension(item.dimension),
        raw=visible,
        score=item.score,
        weight=item.weight.quantize(_CENT, rounding=ROUND_HALF_UP),
        sample_size=item.sample_size,
        low_confidence=item.low_confidence,
    )


def _dimension_name(dimension: object) -> str:
    value = getattr(dimension, "value", dimension)
    return str(value)
