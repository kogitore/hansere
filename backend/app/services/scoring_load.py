from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.models import tables
from app.models.enums import LeadTimeSource, PurchaseOrderStatus
from app.scoring import LineRecord, ReceiptRecord, ScoreRequest, SupplierRecord
from app.scoring.constants import WINDOW_DAYS

_TAIPEI = ZoneInfo("Asia/Taipei")
_RANK = {
    LeadTimeSource.SUPPLIER_DEFAULT: 0,
    LeadTimeSource.ITEM: 1,
    LeadTimeSource.ITEM_METHOD: 2,
}
_OPEN = (PurchaseOrderStatus.SUBMITTED, PurchaseOrderStatus.PARTIALLY_RECEIVED)


@dataclass(frozen=True)
class SupplierFact:
    id: int
    code: str
    name: str
    is_active: bool
    lead_time_days: int


@dataclass(frozen=True)
class _Line:
    id: int
    line_no: int
    product_id: int
    ordered: int
    unit_cost: Decimal
    promised: date | None


@dataclass(frozen=True)
class _Receipt:
    line_id: int
    product_id: int
    quantity: int
    rejected: int
    receipt_day: date
    delivered: date


@dataclass(frozen=True)
class _Header:
    id: int
    po_number: str
    supplier_id: int
    supplier_code: str
    supplier_name: str
    default_lead: int
    status: PurchaseOrderStatus
    order_date: date
    submitted_at: datetime | None
    eta_latest: date | None
    method_id: int | None


@dataclass(frozen=True)
class DeliveryFact:
    supplier_id: int
    receipt_date: date
    lead_days: int
    on_time: bool


@dataclass(frozen=True)
class OpenOrderFact:
    id: int
    po_number: str
    supplier_id: int
    supplier_code: str
    supplier_name: str
    submitted_on: date
    dues: tuple[date, ...]


@dataclass(frozen=True)
class AcceptedSpend:
    supplier_id: int
    supplier_code: str
    supplier_name: str
    product_id: int
    unit_cost: Decimal
    accepted_qty: int


@dataclass(frozen=True)
class OpenSpendLine:
    supplier_id: int
    supplier_code: str
    supplier_name: str
    product_id: int
    unit_cost: Decimal
    ordered: int
    accepted_to_date: int


def load_score_request(session: Session, day: date) -> ScoreRequest:
    start = day - timedelta(days=WINDOW_DAYS - 1)
    suppliers = _suppliers(session)
    receipts, lines = _score_rows(session, start, day)
    ordered = set(session.scalars(select(tables.PurchaseOrder.supplier_id).distinct()).all())
    return ScoreRequest(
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
        weights=_weights(session),
    )


def load_deliveries(session: Session, start: date, end: date) -> list[DeliveryFact]:
    start_at, end_at = _bounds(start, end)
    ids = _receipt_po_ids(session, start_at, end_at)
    headers = _headers(session, ids)
    lines = _lines_for(session, ids)
    receipts = _receipts_between(session, ids, start_at, end_at)
    found: list[DeliveryFact] = []
    for header, dues in _dated(session, headers, lines):
        submitted = _submitted_day(header)
        if submitted is None or header.status == PurchaseOrderStatus.CANCELLED:
            continue
        for item in receipts.get(header.id, []):
            due = dues.get(item.line_id)
            if due is None or not (start <= item.receipt_day <= end):
                continue
            found.append(
                DeliveryFact(
                    supplier_id=header.supplier_id,
                    receipt_date=item.receipt_day,
                    lead_days=_elapsed(item.delivered, submitted),
                    on_time=item.delivered <= due,
                )
            )
    return found


def load_open_orders(session: Session) -> list[OpenOrderFact]:
    po = tables.PurchaseOrder
    supplier = tables.Supplier
    line = tables.PurchaseOrderLine
    rows = session.execute(
        select(
            po.id.label("po_id"),
            po.po_number,
            po.status,
            po.order_date,
            po.submitted_at,
            po.eta_latest_date,
            po.shipping_method_id,
            supplier.id.label("supplier_id"),
            supplier.code.label("supplier_code"),
            supplier.name.label("supplier_name"),
            supplier.lead_time_days.label("default_lead"),
            line.id.label("line_id"),
            line.line_no,
            line.product_id,
            line.promised_date,
        )
        .join(supplier, supplier.id == po.supplier_id)
        .outerjoin(line, line.purchase_order_id == po.id)
        .where(po.status.in_(_OPEN), po.submitted_at.is_not(None))
        .order_by(po.id, line.line_no)
    ).all()
    grouped: dict[int, tuple[_Header, list[_Line]]] = {}
    order: list[int] = []
    for row in rows:
        bucket = grouped.get(row.po_id)
        if bucket is None:
            header = _header_from(
                row.po_id,
                row.po_number,
                row.supplier_id,
                row.supplier_code,
                row.supplier_name,
                row.default_lead,
                row.status,
                row.order_date,
                row.submitted_at,
                row.eta_latest_date,
                row.shipping_method_id,
            )
            bucket = (header, [])
            grouped[row.po_id] = bucket
            order.append(row.po_id)
        if row.line_id is not None:
            bucket[1].append(
                _Line(
                    id=row.line_id,
                    line_no=row.line_no,
                    product_id=row.product_id,
                    ordered=0,
                    unit_cost=Decimal(0),
                    promised=row.promised_date,
                )
            )
    headers = [grouped[po_id][0] for po_id in order]
    lines = {po_id: grouped[po_id][1] for po_id in order}
    facts: list[OpenOrderFact] = []
    for header, dues in _dated(session, headers, lines):
        submitted = _submitted_day(header)
        if submitted is None:
            continue
        facts.append(
            OpenOrderFact(
                id=header.id,
                po_number=header.po_number,
                supplier_id=header.supplier_id,
                supplier_code=header.supplier_code,
                supplier_name=header.supplier_name,
                submitted_on=submitted,
                dues=tuple(dues[line.id] for line in lines.get(header.id, [])),
            )
        )
    return facts


def load_spend(
    session: Session,
    start: date,
    end: date,
) -> tuple[list[AcceptedSpend], list[OpenSpendLine]]:
    return _accepted_spend(session, start, end), _open_spend(session, end)


def _score_rows(
    session: Session,
    start: date,
    end: date,
) -> tuple[list[ReceiptRecord], list[LineRecord]]:
    lead, transit = _horizon(session)
    ids = _score_po_ids(session, start, end, lead, transit)
    headers = _headers(session, ids)
    lines = _lines_for(session, ids)
    receipts = _score_receipts(session, ids, start, end)
    score_receipts: list[ReceiptRecord] = []
    score_lines: list[LineRecord] = []
    for header, dues in _dated(session, headers, lines):
        if header.status == PurchaseOrderStatus.CANCELLED:
            continue
        submitted = _submitted_day(header)
        accepted: dict[int, list[tuple[date, int]]] = defaultdict(list)
        for item in receipts.get(header.id, []):
            if item.line_id not in dues:
                continue
            accepted[item.line_id].append((item.delivered, item.quantity - item.rejected))
            if submitted is None or not (start <= item.receipt_day <= end):
                continue
            score_receipts.append(
                ReceiptRecord(
                    supplier_id=header.supplier_id,
                    supplier_code=header.supplier_code,
                    supplier_name=header.supplier_name,
                    product_id=item.product_id,
                    line_id=item.line_id,
                    quantity=item.quantity,
                    quantity_rejected=item.rejected,
                    receipt_date=item.receipt_day,
                    delivery_date=item.delivered,
                    submitted_date=submitted,
                    unit_cost=_cost(lines.get(header.id, []), item.line_id),
                    due_date=dues[item.line_id],
                )
            )
        for line in lines.get(header.id, []):
            due = dues[line.id]
            if not (start <= due <= end):
                continue
            score_lines.append(
                LineRecord(
                    supplier_id=header.supplier_id,
                    supplier_code=header.supplier_code,
                    supplier_name=header.supplier_name,
                    product_id=line.product_id,
                    line_id=line.id,
                    ordered_quantity=line.ordered,
                    due_date=due,
                    receipts=tuple(accepted.get(line.id, ())),
                )
            )
    return score_receipts, score_lines


def _accepted_spend(session: Session, start: date, end: date) -> list[AcceptedSpend]:
    po = tables.PurchaseOrder
    supplier = tables.Supplier
    line = tables.PurchaseOrderLine
    gr = tables.GoodsReceipt
    item = tables.GoodsReceiptLine
    start_at, end_at = _bounds(start, end)
    rows = session.execute(
        select(
            supplier.id.label("supplier_id"),
            supplier.code.label("supplier_code"),
            supplier.name.label("supplier_name"),
            line.product_id,
            line.unit_cost,
            item.quantity,
            item.quantity_rejected,
            gr.received_at,
        )
        .select_from(po)
        .join(supplier, supplier.id == po.supplier_id)
        .join(line, line.purchase_order_id == po.id)
        .join(gr, gr.purchase_order_id == po.id)
        .join(
            item,
            and_(
                item.goods_receipt_id == gr.id,
                item.purchase_order_line_id == line.id,
            ),
        )
        .where(
            po.status != PurchaseOrderStatus.CANCELLED,
            po.submitted_at.is_not(None),
            gr.received_at >= start_at,
            gr.received_at < end_at,
        )
        .order_by(po.id, gr.id, item.id)
    ).all()
    found: list[AcceptedSpend] = []
    for row in rows:
        receipt_day = _taipei_date(row.received_at)
        if not (start <= receipt_day <= end):
            continue
        found.append(
            AcceptedSpend(
                supplier_id=row.supplier_id,
                supplier_code=row.supplier_code,
                supplier_name=row.supplier_name,
                product_id=row.product_id,
                unit_cost=row.unit_cost,
                accepted_qty=row.quantity - row.quantity_rejected,
            )
        )
    return found


def _open_spend(session: Session, end: date) -> list[OpenSpendLine]:
    po = tables.PurchaseOrder
    supplier = tables.Supplier
    line = tables.PurchaseOrderLine
    gr = tables.GoodsReceipt
    item = tables.GoodsReceiptLine
    end_at = _bounds(end, end)[1]
    rows = session.execute(
        select(
            po.id.label("po_id"),
            supplier.id.label("supplier_id"),
            supplier.code.label("supplier_code"),
            supplier.name.label("supplier_name"),
            line.id.label("line_id"),
            line.product_id,
            line.unit_cost,
            line.quantity_ordered,
        )
        .join(supplier, supplier.id == po.supplier_id)
        .join(line, line.purchase_order_id == po.id)
        .where(po.status.in_(_OPEN), po.submitted_at.is_not(None))
        .order_by(po.id, line.line_no)
    ).all()
    accepted: dict[int, int] = defaultdict(int)
    taken = session.execute(
        select(
            item.purchase_order_line_id,
            item.quantity,
            item.quantity_rejected,
            gr.received_at,
        )
        .join(gr, gr.id == item.goods_receipt_id)
        .join(po, po.id == gr.purchase_order_id)
        .where(
            po.status.in_(_OPEN),
            po.submitted_at.is_not(None),
            gr.received_at < end_at,
        )
        .order_by(gr.id, item.id)
    ).all()
    for row in taken:
        if _taipei_date(row.received_at) <= end:
            accepted[row.purchase_order_line_id] += row.quantity - row.quantity_rejected
    return [
        OpenSpendLine(
            supplier_id=row.supplier_id,
            supplier_code=row.supplier_code,
            supplier_name=row.supplier_name,
            product_id=row.product_id,
            unit_cost=row.unit_cost,
            ordered=row.quantity_ordered,
            accepted_to_date=accepted.get(row.line_id, 0),
        )
        for row in rows
    ]


def _score_po_ids(session: Session, start: date, end: date, lead: int, transit: int) -> list[int]:
    start_at, end_at = _bounds(start, end)
    po = tables.PurchaseOrder
    line = tables.PurchaseOrderLine
    open_ended = po.status != PurchaseOrderStatus.CANCELLED
    draft_floor = start - timedelta(days=lead + transit)
    plain_floor = start - timedelta(days=lead)
    due_ids = session.scalars(
        select(po.id)
        .join(line, line.purchase_order_id == po.id)
        .where(
            open_ended,
            or_(
                and_(
                    line.promised_date.is_not(None),
                    line.promised_date >= start,
                    line.promised_date <= end,
                ),
                and_(
                    line.promised_date.is_(None),
                    po.status == PurchaseOrderStatus.DRAFT,
                    po.order_date <= end,
                    po.order_date >= draft_floor,
                ),
                and_(
                    line.promised_date.is_(None),
                    po.status != PurchaseOrderStatus.DRAFT,
                    po.eta_latest_date.is_not(None),
                    po.eta_latest_date >= start,
                    po.eta_latest_date <= end,
                ),
                and_(
                    line.promised_date.is_(None),
                    po.status != PurchaseOrderStatus.DRAFT,
                    po.eta_latest_date.is_(None),
                    po.order_date <= end,
                    po.order_date >= plain_floor,
                ),
            ),
        )
    ).all()
    return sorted(set(_receipt_po_ids(session, start_at, end_at)) | set(due_ids))


def _receipt_po_ids(session: Session, start_at: datetime, end_at: datetime) -> list[int]:
    po = tables.PurchaseOrder
    gr = tables.GoodsReceipt
    return list(
        session.scalars(
            select(po.id)
            .join(gr, gr.purchase_order_id == po.id)
            .where(
                po.status != PurchaseOrderStatus.CANCELLED,
                po.submitted_at.is_not(None),
                gr.received_at >= start_at,
                gr.received_at < end_at,
            )
        ).all()
    )


def _headers(session: Session, ids: list[int]) -> list[_Header]:
    if not ids:
        return []
    po = tables.PurchaseOrder
    supplier = tables.Supplier
    rows = session.execute(
        select(
            po.id.label("po_id"),
            po.po_number,
            po.status,
            po.order_date,
            po.submitted_at,
            po.eta_latest_date,
            po.shipping_method_id,
            supplier.id.label("supplier_id"),
            supplier.code.label("supplier_code"),
            supplier.name.label("supplier_name"),
            supplier.lead_time_days.label("default_lead"),
        )
        .join(supplier, supplier.id == po.supplier_id)
        .where(po.id.in_(ids))
        .order_by(po.id)
    ).all()
    return [
        _header_from(
            row.po_id,
            row.po_number,
            row.supplier_id,
            row.supplier_code,
            row.supplier_name,
            row.default_lead,
            row.status,
            row.order_date,
            row.submitted_at,
            row.eta_latest_date,
            row.shipping_method_id,
        )
        for row in rows
    ]


def _lines_for(session: Session, ids: list[int]) -> dict[int, list[_Line]]:
    grouped: dict[int, list[_Line]] = defaultdict(list)
    if not ids:
        return grouped
    line = tables.PurchaseOrderLine
    rows = session.execute(
        select(
            line.id,
            line.purchase_order_id,
            line.line_no,
            line.product_id,
            line.quantity_ordered,
            line.unit_cost,
            line.promised_date,
        )
        .where(line.purchase_order_id.in_(ids))
        .order_by(line.purchase_order_id, line.line_no)
    ).all()
    for row in rows:
        grouped[row.purchase_order_id].append(
            _Line(
                id=row.id,
                line_no=row.line_no,
                product_id=row.product_id,
                ordered=row.quantity_ordered,
                unit_cost=row.unit_cost,
                promised=row.promised_date,
            )
        )
    return grouped


def _receipts_between(
    session: Session,
    ids: list[int],
    start_at: datetime,
    end_at: datetime,
) -> dict[int, list[_Receipt]]:
    return _receipt_rows(
        session,
        ids,
        and_(
            tables.GoodsReceipt.received_at >= start_at,
            tables.GoodsReceipt.received_at < end_at,
        ),
    )


def _score_receipts(
    session: Session,
    ids: list[int],
    start: date,
    end: date,
) -> dict[int, list[_Receipt]]:
    start_at, end_at = _bounds(start, end)
    gr = tables.GoodsReceipt
    return _receipt_rows(
        session,
        ids,
        or_(
            and_(gr.received_at >= start_at, gr.received_at < end_at),
            gr.delivered_date <= end,
        ),
    )


def _receipt_rows(session: Session, ids: list[int], window: object) -> dict[int, list[_Receipt]]:
    grouped: dict[int, list[_Receipt]] = defaultdict(list)
    if not ids:
        return grouped
    gr = tables.GoodsReceipt
    item = tables.GoodsReceiptLine
    rows = session.execute(
        select(
            gr.purchase_order_id,
            gr.received_at,
            gr.delivered_date,
            item.purchase_order_line_id,
            item.product_id,
            item.quantity,
            item.quantity_rejected,
        )
        .join(item, item.goods_receipt_id == gr.id)
        .where(gr.purchase_order_id.in_(ids), window)
        .order_by(gr.purchase_order_id, gr.id, item.id)
    ).all()
    for row in rows:
        grouped[row.purchase_order_id].append(
            _Receipt(
                line_id=row.purchase_order_line_id,
                product_id=row.product_id,
                quantity=row.quantity,
                rejected=row.quantity_rejected,
                receipt_day=_taipei_date(row.received_at),
                delivered=row.delivered_date,
            )
        )
    return grouped


def _dated(
    session: Session,
    headers: list[_Header],
    lines: dict[int, list[_Line]],
) -> list[tuple[_Header, dict[int, date]]]:
    if not headers:
        return []
    lead_index = _lead_index(session, {header.supplier_id for header in headers})
    transit = _transit(session)
    dated: list[tuple[_Header, dict[int, date]]] = []
    for header in headers:
        order_lines = lines.get(header.id, [])
        lead_days = _lead_days(
            header.supplier_id,
            header.default_lead,
            header.method_id,
            order_lines,
            lead_index,
        )
        transit_max = None if header.method_id not in transit else transit[header.method_id][1]
        dues = {
            line.id: _due(
                line.promised,
                header.status,
                header.order_date,
                header.eta_latest,
                lead_days,
                transit_max,
            )
            for line in order_lines
        }
        dated.append((header, dues))
    return dated


def _suppliers(session: Session) -> tuple[SupplierFact, ...]:
    rows = session.execute(
        select(
            tables.Supplier.id,
            tables.Supplier.code,
            tables.Supplier.name,
            tables.Supplier.is_active,
            tables.Supplier.lead_time_days,
        )
    ).all()
    return tuple(
        SupplierFact(
            id=row.id,
            code=row.code,
            name=row.name,
            is_active=row.is_active,
            lead_time_days=row.lead_time_days,
        )
        for row in rows
    )


def _weights(session: Session) -> dict[str, Decimal]:
    rows = session.execute(
        select(tables.ScoringWeight.dimension, tables.ScoringWeight.weight)
    ).all()
    return {_dimension_name(row.dimension): row.weight for row in rows}


def _horizon(session: Session) -> tuple[int, int]:
    lead = session.scalar(
        select(tables.Supplier.lead_time_days)
        .order_by(tables.Supplier.lead_time_days.desc())
        .limit(1)
    )
    override = session.scalar(
        select(tables.LeadTime.lead_time_days)
        .order_by(tables.LeadTime.lead_time_days.desc())
        .limit(1)
    )
    transit = session.scalar(
        select(tables.ShippingMethod.transit_days_max)
        .order_by(tables.ShippingMethod.transit_days_max.desc())
        .limit(1)
    )
    return max(lead or 0, override or 0), transit or 0


def _lead_index(session: Session, supplier_ids: set[int]) -> dict[tuple[int, int, int | None], int]:
    if not supplier_ids:
        return {}
    rows = session.execute(
        select(
            tables.LeadTime.supplier_id,
            tables.LeadTime.product_id,
            tables.LeadTime.shipping_method_id,
            tables.LeadTime.lead_time_days,
        ).where(tables.LeadTime.supplier_id.in_(supplier_ids))
    ).all()
    return {
        (row.supplier_id, row.product_id, row.shipping_method_id): row.lead_time_days
        for row in rows
    }


def _transit(session: Session) -> dict[int, tuple[int, int]]:
    rows = session.execute(
        select(
            tables.ShippingMethod.id,
            tables.ShippingMethod.transit_days_min,
            tables.ShippingMethod.transit_days_max,
        )
    ).all()
    return {row.id: (row.transit_days_min, row.transit_days_max) for row in rows}


def _header_from(
    po_id: int,
    po_number: str,
    supplier_id: int,
    supplier_code: str,
    supplier_name: str,
    default_lead: int,
    status: object,
    order_date: date,
    submitted_at: datetime | None,
    eta_latest: date | None,
    method_id: int | None,
) -> _Header:
    return _Header(
        id=po_id,
        po_number=po_number,
        supplier_id=supplier_id,
        supplier_code=supplier_code,
        supplier_name=supplier_name,
        default_lead=default_lead,
        status=PurchaseOrderStatus(status),
        order_date=order_date,
        submitted_at=submitted_at,
        eta_latest=eta_latest,
        method_id=method_id,
    )


def _cost(lines: list[_Line], line_id: int) -> Decimal:
    for line in lines:
        if line.id == line_id:
            return line.unit_cost
    return Decimal(0)


def _submitted_day(header: _Header) -> date | None:
    if header.submitted_at is None:
        return None
    return _taipei_date(header.submitted_at)


def _lead_days(
    supplier_id: int,
    default_days: int,
    method_id: int | None,
    lines: list[_Line],
    lead_index: dict[tuple[int, int, int | None], int],
) -> int:
    if not lines:
        return default_days
    chosen = _resolve(supplier_id, lines[0].product_id, method_id, default_days, lead_index)
    for line in lines[1:]:
        resolved = _resolve(supplier_id, line.product_id, method_id, default_days, lead_index)
        if (resolved[0], _RANK[resolved[1]]) > (chosen[0], _RANK[chosen[1]]):
            chosen = resolved
    return chosen[0]


def _resolve(
    supplier_id: int,
    product_id: int,
    method_id: int | None,
    default_days: int,
    lead_index: dict[tuple[int, int, int | None], int],
) -> tuple[int, LeadTimeSource]:
    if method_id is not None:
        specific = lead_index.get((supplier_id, product_id, method_id))
        if specific is not None:
            return specific, LeadTimeSource.ITEM_METHOD
    item = lead_index.get((supplier_id, product_id, None))
    if item is not None:
        return item, LeadTimeSource.ITEM
    return default_days, LeadTimeSource.SUPPLIER_DEFAULT


def _due(
    promised: date | None,
    status: PurchaseOrderStatus,
    order_date: date,
    eta_latest: date | None,
    lead_days: int,
    transit_max: int | None,
) -> date:
    if promised is not None:
        return promised
    eta = _committed_latest(status, order_date, eta_latest, lead_days, transit_max)
    if eta is not None:
        return eta
    return order_date + timedelta(days=lead_days)


def _committed_latest(
    status: PurchaseOrderStatus,
    order_date: date,
    eta_latest: date | None,
    lead_days: int,
    transit_max: int | None,
) -> date | None:
    if status != PurchaseOrderStatus.DRAFT:
        return eta_latest
    if transit_max is None:
        return None
    return order_date + timedelta(days=lead_days + transit_max)


def _bounds(start: date, end: date) -> tuple[datetime, datetime]:
    return (
        datetime.combine(start, time.min, tzinfo=_TAIPEI),
        datetime.combine(end + timedelta(days=1), time.min, tzinfo=_TAIPEI),
    )


def _elapsed(delivered: date, submitted: date) -> int:
    days = (delivered - submitted).days
    if days < 0:
        return 0
    return days


def _taipei_date(moment: datetime) -> date:
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return moment.astimezone(_TAIPEI).date()


def _dimension_name(dimension: object) -> str:
    value = getattr(dimension, "value", dimension)
    return str(value)
