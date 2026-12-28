from collections.abc import Callable, Sequence
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from app.models.enums import LeadTimeSource, PurchaseOrderStatus

_TAIPEI = ZoneInfo("Asia/Taipei")
RANK_BY_SOURCE = {
    LeadTimeSource.SUPPLIER_DEFAULT: 0,
    LeadTimeSource.ITEM: 1,
    LeadTimeSource.ITEM_METHOD: 2,
}
LeadLookup = Callable[[int, int | None], int | None]


def item_lead(
    default_days: int,
    product_id: int,
    method_id: int | None,
    lookup: LeadLookup,
) -> tuple[int, LeadTimeSource]:
    if method_id is not None:
        specific = lookup(product_id, method_id)
        if specific is not None:
            return specific, LeadTimeSource.ITEM_METHOD
    item = lookup(product_id, None)
    if item is not None:
        return item, LeadTimeSource.ITEM
    return default_days, LeadTimeSource.SUPPLIER_DEFAULT


def order_lead(
    default_days: int,
    method_id: int | None,
    product_ids: Sequence[int],
    lookup: LeadLookup,
) -> tuple[int, LeadTimeSource]:
    if not product_ids:
        return default_days, LeadTimeSource.SUPPLIER_DEFAULT
    chosen = item_lead(default_days, product_ids[0], method_id, lookup)
    for product_id in product_ids[1:]:
        resolved = item_lead(default_days, product_id, method_id, lookup)
        if (resolved[0], RANK_BY_SOURCE[resolved[1]]) > (chosen[0], RANK_BY_SOURCE[chosen[1]]):
            chosen = resolved
    return chosen


def committed_latest(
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


def line_due(
    promised: date | None,
    status: PurchaseOrderStatus,
    order_date: date,
    eta_latest: date | None,
    lead_days: int,
    transit_max: int | None,
) -> date:
    if promised is not None:
        return promised
    eta = committed_latest(status, order_date, eta_latest, lead_days, transit_max)
    if eta is not None:
        return eta
    return order_date + timedelta(days=lead_days)


def computed_window(
    base: date,
    lead_days: int,
    transit_min: int | None,
    transit_max: int | None,
) -> tuple[date | None, date | None]:
    if transit_min is None or transit_max is None:
        return None, None
    ready = base + timedelta(days=lead_days)
    return ready + timedelta(days=transit_min), ready + timedelta(days=transit_max)


def po_base_date(
    status: PurchaseOrderStatus,
    submitted_at: datetime | None,
    order_date: date,
) -> date:
    if status == PurchaseOrderStatus.DRAFT or submitted_at is None:
        return order_date
    return _taipei_date(submitted_at)


def _taipei_date(moment: datetime) -> date:
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return moment.astimezone(_TAIPEI).date()
