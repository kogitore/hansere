from datetime import date

from app.models import tables
from app.models.enums import EtaSource, PurchaseOrderStatus, ShipmentStatus
from app.services.delivery_rules import line_due
from app.services.lead_times import effective_lead_time


def line_current_eta(
    po: tables.PurchaseOrder,
    line: tables.PurchaseOrderLine,
    shipments: list[tables.Shipment],
) -> tuple[date | None, date | None, EtaSource]:
    if line.quantity_received == line.quantity_ordered:
        return None, None, EtaSource.RECEIVED
    earliest: date | None = None
    latest: date | None = None
    found = False
    for shipment in shipments:
        if shipment.status != ShipmentStatus.IN_TRANSIT:
            continue
        carries = any(item.purchase_order_line_id == line.id for item in shipment.lines)
        if not carries:
            continue
        found = True
        if earliest is None or shipment.eta_earliest_date < earliest:
            earliest = shipment.eta_earliest_date
        if latest is None or shipment.eta_latest_date > latest:
            latest = shipment.eta_latest_date
    if found:
        return earliest, latest, EtaSource.SHIPMENT
    if line.promised_date is not None:
        return line.promised_date, line.promised_date, EtaSource.PROMISED
    if po.status != PurchaseOrderStatus.DRAFT:
        if po.eta_earliest_date is None and po.eta_latest_date is None:
            return None, None, EtaSource.NONE
        return po.eta_earliest_date, po.eta_latest_date, EtaSource.ORDER
    from app.services.presenters import computed_po_eta

    computed_earliest, computed_latest = computed_po_eta(po)
    if computed_earliest is None and computed_latest is None:
        return None, None, EtaSource.NONE
    return computed_earliest, computed_latest, EtaSource.COMPUTED


def order_current_eta(
    po: tables.PurchaseOrder,
    shipments: list[tables.Shipment],
) -> tuple[date | None, date | None, EtaSource]:
    if not po.lines:
        return None, None, EtaSource.NONE
    open_lines = [line for line in po.lines if line.quantity_received < line.quantity_ordered]
    if not open_lines:
        return None, None, EtaSource.RECEIVED
    chosen: tuple[date | None, date | None, EtaSource] | None = None
    chosen_key: tuple[bool, date, bool, date] | None = None
    for line in sorted(open_lines, key=lambda item: item.line_no):
        earliest, latest, source = line_current_eta(po, line, shipments)
        key = (
            latest is not None,
            latest if latest is not None else date.min,
            earliest is not None,
            earliest if earliest is not None else date.min,
        )
        if chosen is None or chosen_key is None or key > chosen_key:
            chosen = (earliest, latest, source)
            chosen_key = key
    if chosen is None:
        return None, None, EtaSource.NONE
    return chosen


def line_due_date(po: tables.PurchaseOrder, line: tables.PurchaseOrderLine) -> date:
    if line.promised_date is not None:
        return line_due(line.promised_date, po.status, po.order_date, None, 0, None)
    if po.status != PurchaseOrderStatus.DRAFT:
        return line_due(
            None,
            po.status,
            po.order_date,
            po.eta_latest_date,
            0 if po.eta_latest_date is not None else effective_lead_time(po).days,
            None,
        )
    method = po.shipping_method
    transit_max = None if method is None else method.transit_days_max
    return line_due(
        None,
        po.status,
        po.order_date,
        po.eta_latest_date,
        effective_lead_time(po).days,
        transit_max,
    )
