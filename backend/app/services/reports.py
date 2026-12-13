from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models import tables
from app.models.enums import PurchaseOrderStatus
from app.schemas import (
    LeadTimeBuckets,
    LeadTimeDistribution,
    LeadTimeDistributionRow,
    OnTimeTrend,
    OnTimeTrendPoint,
    OnTimeTrendSeries,
    OpenPoAging,
    OpenPoAgingBuckets,
    OpenPoAgingOrder,
    Scorecard,
    SpendGroupBy,
    SpendReport,
    SpendRow,
)
from app.scoring.constants import WINDOW_DAYS
from app.services.eta import line_due_date
from app.services.scorecards import ranked_scorecards

_TAIPEI = ZoneInfo("Asia/Taipei")
_FOUR = Decimal("0.0001")
_TENTH = Decimal("0.1")
_CENT = Decimal("0.01")
_OPEN = (PurchaseOrderStatus.SUBMITTED, PurchaseOrderStatus.PARTIALLY_RECEIVED)
_P25 = Decimal("0.25")
_P50 = Decimal("0.50")
_P75 = Decimal("0.75")


@dataclass(frozen=True)
class _Delivery:
    supplier_id: int
    receipt_date: date
    lead_days: int
    on_time: bool


def report_supplier_ranking(
    session: Session,
    user: object,
    as_of: date | None,
) -> list[Scorecard]:
    del user
    return ranked_scorecards(session, _as_of(as_of), None, None)


def report_on_time_trend(
    session: Session,
    user: object,
    as_of: date | None,
    months: int,
) -> OnTimeTrend:
    del user
    day = _as_of(as_of)
    suppliers = _active_suppliers(session)
    active = {supplier.id for supplier in suppliers}
    deliveries = [item for item in _deliveries(session) if item.supplier_id in active]
    span = _month_span(day, months)
    counts = {supplier.id: [[0, 0] for _ in span] for supplier in suppliers}
    for item in deliveries:
        for index, (_, _, start, end) in enumerate(span):
            if start <= item.receipt_date <= end:
                counts[item.supplier_id][index][0] += 1
                if item.on_time:
                    counts[item.supplier_id][index][1] += 1
                break
    series: list[OnTimeTrendSeries] = []
    event_count = 0
    for supplier in suppliers:
        points: list[OnTimeTrendPoint] = []
        for (year, month, _, _), (events, on_time) in zip(
            span,
            counts[supplier.id],
            strict=True,
        ):
            event_count += events
            rate = None if events == 0 else _rate(on_time, events)
            points.append(
                OnTimeTrendPoint(
                    year=year,
                    month=month,
                    events=events,
                    on_time_events=on_time,
                    rate=rate,
                )
            )
        series.append(
            OnTimeTrendSeries(
                supplier_id=supplier.id,
                supplier_code=supplier.code,
                supplier_name=supplier.name,
                points=points,
            )
        )
    return OnTimeTrend(as_of=day, months=months, event_count=event_count, series=series)


def report_lead_time_distribution(
    session: Session,
    user: object,
    as_of: date | None,
) -> LeadTimeDistribution:
    del user
    day = _as_of(as_of)
    start = _window_start(day)
    suppliers = _active_suppliers(session)
    active = {supplier.id for supplier in suppliers}
    leads: dict[int, list[int]] = {}
    for item in _deliveries(session):
        if item.supplier_id not in active:
            continue
        if start <= item.receipt_date <= day:
            leads.setdefault(item.supplier_id, []).append(item.lead_days)
    rows: list[LeadTimeDistributionRow] = []
    for supplier in suppliers:
        values = leads.get(supplier.id)
        if not values:
            continue
        rows.append(_distribution_row(supplier, values))
    return LeadTimeDistribution(
        as_of=day,
        window_start=start,
        event_count=sum(row.sample_size for row in rows),
        rows=rows,
    )


def report_open_po_aging(
    session: Session,
    user: object,
    as_of: date | None,
) -> OpenPoAging:
    del user
    day = _as_of(as_of)
    orders: list[OpenPoAgingOrder] = []
    for purchase_order in _purchase_orders(session):
        if purchase_order.status not in _OPEN or purchase_order.submitted_at is None:
            continue
        submitted_on = _taipei_date(purchase_order.submitted_at)
        dues = [line_due_date(purchase_order, line) for line in purchase_order.lines]
        if dues:
            due = min(dues)
            days_late = (day - due).days
        else:
            due = None
            days_late = None
        supplier = purchase_order.supplier
        orders.append(
            OpenPoAgingOrder(
                purchase_order_id=purchase_order.id,
                po_number=purchase_order.po_number,
                supplier_id=supplier.id,
                supplier_code=supplier.code,
                supplier_name=supplier.name,
                submitted_on=submitted_on,
                age_days=(day - submitted_on).days,
                due_date=due,
                days_late=days_late,
            )
        )
    orders.sort(key=lambda row: (-row.age_days, row.po_number))
    late = [row for row in orders if row.days_late is not None and row.days_late > 0]
    late.sort(key=lambda row: (-(row.days_late or 0), row.po_number))
    counts = {"days_0_7": 0, "days_8_30": 0, "days_31_60": 0, "days_60_plus": 0}
    for row in orders:
        bucket = _age_bucket(row.age_days)
        if bucket is not None:
            counts[bucket] += 1
    return OpenPoAging(
        as_of=day,
        orders=orders,
        buckets=OpenPoAgingBuckets(**counts),
        late=late,
    )


def report_spend(
    session: Session,
    user: object,
    as_of: date | None,
    group_by: SpendGroupBy,
) -> SpendReport:
    del user
    day = _as_of(as_of)
    start = _window_start(day)
    products = {row.id: row for row in session.scalars(select(tables.Product)).all()}
    accepted: dict[int, Decimal] = defaultdict(lambda: Decimal(0))
    committed: dict[int, Decimal] = defaultdict(lambda: Decimal(0))
    labels: dict[int, tuple[str, str]] = {}
    for purchase_order in _purchase_orders(session):
        supplier = purchase_order.supplier
        cancelled = purchase_order.status == PurchaseOrderStatus.CANCELLED
        submitted = purchase_order.submitted_at is not None
        lines = {line.id: line for line in purchase_order.lines}
        accepted_to_date: dict[int, int] = defaultdict(int)
        for receipt in purchase_order.receipts:
            receipt_day = _taipei_date(receipt.received_at)
            for item in receipt.lines:
                line = lines.get(item.purchase_order_line_id)
                if line is None:
                    continue
                accepted_qty = item.quantity - item.quantity_rejected
                if receipt_day <= day:
                    accepted_to_date[line.id] += accepted_qty
                if cancelled or not submitted or not (start <= receipt_day <= day):
                    continue
                product = products[line.product_id]
                key, code, name = _group(group_by, supplier, product)
                labels[key] = (code, name)
                accepted[key] += Decimal(accepted_qty) * line.unit_cost
        if purchase_order.status not in _OPEN:
            continue
        for line in purchase_order.lines:
            remaining = line.quantity_ordered - accepted_to_date.get(line.id, 0)
            if remaining < 0:
                remaining = 0
            product = products[line.product_id]
            key, code, name = _group(group_by, supplier, product)
            labels[key] = (code, name)
            committed[key] += Decimal(remaining) * line.unit_cost
    rows: list[SpendRow] = []
    for key, (code, name) in labels.items():
        spent = _cents(accepted[key])
        open_amount = _cents(committed[key])
        if spent > 0 or open_amount > 0:
            rows.append(
                SpendRow(
                    group_id=key,
                    group_code=code,
                    group_name=name,
                    accepted_spend=spent,
                    open_committed=open_amount,
                )
            )
    rows.sort(key=lambda row: row.group_code)
    return SpendReport(
        as_of=day,
        window_start=start,
        group_by=group_by,
        rows=rows,
        accepted_spend_total=_cents(sum((row.accepted_spend for row in rows), Decimal(0))),
        open_committed_total=_cents(sum((row.open_committed for row in rows), Decimal(0))),
    )


def _as_of(as_of: date | None) -> date:
    if as_of is None:
        return datetime.now(_TAIPEI).date()
    return as_of


def _window_start(day: date) -> date:
    return day - timedelta(days=WINDOW_DAYS - 1)


def _taipei_date(moment: datetime) -> date:
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return moment.astimezone(_TAIPEI).date()


def _active_suppliers(session: Session) -> list[tables.Supplier]:
    statement = (
        select(tables.Supplier)
        .where(tables.Supplier.is_active.is_(True))
        .order_by(tables.Supplier.code)
    )
    return list(session.scalars(statement).all())


def _purchase_orders(session: Session) -> list[tables.PurchaseOrder]:
    statement = select(tables.PurchaseOrder).options(
        joinedload(tables.PurchaseOrder.supplier),
        joinedload(tables.PurchaseOrder.shipping_method),
        selectinload(tables.PurchaseOrder.lines),
        selectinload(tables.PurchaseOrder.receipts).selectinload(tables.GoodsReceipt.lines),
    )
    return list(session.scalars(statement).unique().all())


def _deliveries(session: Session) -> list[_Delivery]:
    found: list[_Delivery] = []
    for purchase_order in _purchase_orders(session):
        cancelled = purchase_order.status == PurchaseOrderStatus.CANCELLED
        if cancelled or purchase_order.submitted_at is None:
            continue
        submitted = _taipei_date(purchase_order.submitted_at)
        due_by_line = {
            line.id: line_due_date(purchase_order, line) for line in purchase_order.lines
        }
        for receipt in purchase_order.receipts:
            receipt_day = _taipei_date(receipt.received_at)
            delivered_day = receipt.delivered_date
            for item in receipt.lines:
                due = due_by_line.get(item.purchase_order_line_id)
                if due is None:
                    continue
                found.append(
                    _Delivery(
                        supplier_id=purchase_order.supplier_id,
                        receipt_date=receipt_day,
                        lead_days=_lead_days(delivered_day, submitted),
                        on_time=receipt.delivered_date <= due,
                    )
                )
    return found


def _lead_days(receipt_date: date, submitted_date: date) -> int:
    days = (receipt_date - submitted_date).days
    if days < 0:
        return 0
    return days


def _month_span(day: date, months: int) -> list[tuple[int, int, date, date]]:
    first = _shift_month(date(day.year, day.month, 1), -(months - 1))
    span: list[tuple[int, int, date, date]] = []
    for index in range(months):
        start = _shift_month(first, index)
        end = _shift_month(start, 1) - timedelta(days=1)
        if start.year == day.year and start.month == day.month:
            end = day
        span.append((start.year, start.month, start, end))
    return span


def _shift_month(day: date, offset: int) -> date:
    month_index = day.year * 12 + (day.month - 1) + offset
    year, month = divmod(month_index, 12)
    return date(year, month + 1, 1)


def _rate(on_time: int, events: int) -> Decimal:
    return (Decimal(on_time) / Decimal(events)).quantize(_FOUR, rounding=ROUND_HALF_UP)


def _percentile(values: list[int], portion: Decimal) -> Decimal:
    ordered = [Decimal(value) for value in sorted(values)]
    count = len(ordered)
    height = Decimal(count - 1) * portion
    index = int(height)
    fraction = height - Decimal(index)
    if index + 1 >= count:
        return ordered[index]
    return ordered[index] + fraction * (ordered[index + 1] - ordered[index])


def _tenth(value: Decimal) -> Decimal:
    return value.quantize(_TENTH, rounding=ROUND_HALF_UP)


def _cents(value: Decimal) -> Decimal:
    return value.quantize(_CENT, rounding=ROUND_HALF_UP)


def _distribution_row(
    supplier: tables.Supplier,
    values: list[int],
) -> LeadTimeDistributionRow:
    counts = {
        "days_0_3": 0,
        "days_4_7": 0,
        "days_8_14": 0,
        "days_15_21": 0,
        "days_22_30": 0,
        "days_31_plus": 0,
    }
    for value in values:
        counts[_lead_bucket(value)] += 1
    return LeadTimeDistributionRow(
        supplier_id=supplier.id,
        supplier_code=supplier.code,
        supplier_name=supplier.name,
        sample_size=len(values),
        minimum=_tenth(Decimal(min(values))),
        p25=_tenth(_percentile(values, _P25)),
        median=_tenth(_percentile(values, _P50)),
        p75=_tenth(_percentile(values, _P75)),
        maximum=_tenth(Decimal(max(values))),
        buckets=LeadTimeBuckets(**counts),
    )


def _lead_bucket(days: int) -> str:
    if days <= 3:
        return "days_0_3"
    if days <= 7:
        return "days_4_7"
    if days <= 14:
        return "days_8_14"
    if days <= 21:
        return "days_15_21"
    if days <= 30:
        return "days_22_30"
    return "days_31_plus"


def _age_bucket(age: int) -> str | None:
    if 0 <= age <= 7:
        return "days_0_7"
    if 8 <= age <= 30:
        return "days_8_30"
    if 31 <= age <= 60:
        return "days_31_60"
    if age >= 61:
        return "days_60_plus"
    return None


def _group(
    group_by: SpendGroupBy,
    supplier: tables.Supplier,
    product: tables.Product,
) -> tuple[int, str, str]:
    if group_by == SpendGroupBy.PRODUCT:
        return product.id, product.sku, product.name
    return supplier.id, supplier.code, supplier.name
