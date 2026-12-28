from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import joinedload, object_session, selectinload

from app import schemas
from app.errors import NotFoundError
from app.models import tables
from app.models.enums import PurchaseOrderStatus, ShipmentStatus
from app.services.delivery_rules import committed_latest, computed_window, po_base_date
from app.services.eta import line_current_eta, order_current_eta
from app.services.lead_times import effective_lead_time, resolve_lead_time
from app.services.scheduling import suggest_schedule

_TAIPEI = ZoneInfo("Asia/Taipei")


def taipei_today() -> date:
    return datetime.now(_TAIPEI).date()


def supplier_out(row: tables.Supplier) -> schemas.Supplier:
    return schemas.Supplier.model_validate(row)


def product_out(row: tables.Product) -> schemas.Product:
    supplier = row.default_supplier
    return schemas.Product(
        id=row.id,
        sku=row.sku,
        name=row.name,
        description=row.description,
        uom=row.uom,
        standard_cost=row.standard_cost,
        reorder_point=row.reorder_point,
        default_supplier_id=row.default_supplier_id,
        default_supplier_name=None if supplier is None else supplier.name,
        is_active=row.is_active,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def warehouse_out(row: tables.Warehouse) -> schemas.Warehouse:
    return schemas.Warehouse.model_validate(row)


def purchase_order_line_out(
    po: tables.PurchaseOrder,
    line: tables.PurchaseOrderLine,
    quantity_in_transit: int,
    shipments: list[tables.Shipment],
) -> schemas.PurchaseOrderLine:
    earliest, latest, source = line_current_eta(po, line, shipments)
    return schemas.PurchaseOrderLine(
        id=line.id,
        line_no=line.line_no,
        product_id=line.product_id,
        product_sku=line.product.sku,
        product_name=line.product.name,
        uom=line.product.uom,
        quantity_ordered=line.quantity_ordered,
        quantity_received=line.quantity_received,
        quantity_remaining=line.quantity_ordered - line.quantity_received,
        quantity_in_transit=quantity_in_transit,
        unit_cost=line.unit_cost,
        line_total=line.unit_cost * line.quantity_ordered,
        promised_date=line.promised_date,
        eta_earliest_date=earliest,
        eta_latest_date=latest,
        eta_source=source,
    )


def product_purchase_order_line_out(
    po: tables.PurchaseOrder,
    line: tables.PurchaseOrderLine,
    shipments: list[tables.Shipment] | None = None,
) -> schemas.ProductPurchaseOrderLine:
    if shipments is None:
        shipments = _shipments_for(po)
    rendered = purchase_order_line_out(
        po,
        line,
        _in_transit_by_line(shipments).get(line.id, 0),
        shipments,
    )
    return schemas.ProductPurchaseOrderLine(
        purchase_order_id=po.id,
        po_number=po.po_number,
        status=po.status,
        supplier_id=po.supplier_id,
        supplier_name=po.supplier.name,
        warehouse_id=po.warehouse_id,
        warehouse_code=po.warehouse.code,
        order_date=po.order_date,
        need_by_date=po.need_by_date,
        line_id=rendered.id,
        line_no=rendered.line_no,
        quantity_ordered=rendered.quantity_ordered,
        quantity_received=rendered.quantity_received,
        quantity_remaining=rendered.quantity_remaining,
        quantity_in_transit=rendered.quantity_in_transit,
        unit_cost=rendered.unit_cost,
        promised_date=rendered.promised_date,
        eta_earliest_date=rendered.eta_earliest_date,
        eta_latest_date=rendered.eta_latest_date,
    )


def purchase_order_summary_out(po: tables.PurchaseOrder) -> schemas.PurchaseOrderSummary:
    total_amount = sum(
        (line.unit_cost * line.quantity_ordered for line in po.lines),
        Decimal(0),
    )
    method = po.shipping_method
    earliest, latest = _eta_dates(po)
    schedule = suggest_schedule(
        base_date=_po_base_date(po),
        lead_time_days=effective_lead_time(po).days,
        transit_days_max=None if method is None else method.transit_days_max,
        need_date=po.need_by_date,
        today=taipei_today(),
        closed=po.status in (PurchaseOrderStatus.RECEIVED, PurchaseOrderStatus.CANCELLED),
    )
    return schemas.PurchaseOrderSummary(
        id=po.id,
        po_number=po.po_number,
        status=po.status,
        promise_status=_promise_status(po),
        supplier_id=po.supplier_id,
        supplier_name=po.supplier.name,
        warehouse_id=po.warehouse_id,
        warehouse_code=po.warehouse.code,
        order_date=po.order_date,
        need_by_date=po.need_by_date,
        shipping_method_id=po.shipping_method_id,
        shipping_method_name=None if method is None else method.name,
        eta_earliest_date=earliest,
        eta_latest_date=latest,
        suggested_ship_date=schedule.ship_date,
        suggested_delivery_date=schedule.delivery_date,
        schedule_status=schedule.status,
        schedule_days_late=schedule.days_late,
        total_quantity_ordered=sum(line.quantity_ordered for line in po.lines),
        total_quantity_received=sum(line.quantity_received for line in po.lines),
        total_amount=total_amount,
        created_at=po.created_at,
    )


def _promise_status(po: tables.PurchaseOrder) -> schemas.PromiseStatus:
    if not po.lines or all(line.promised_date is None for line in po.lines):
        return schemas.PromiseStatus.UNCONFIRMED
    if all(line.promised_date is not None for line in po.lines):
        return schemas.PromiseStatus.CONFIRMED
    return schemas.PromiseStatus.PARTIAL


def _po_base_date(po: tables.PurchaseOrder) -> date:
    return po_base_date(po.status, po.submitted_at, po.order_date)


def computed_po_eta(po: tables.PurchaseOrder) -> tuple[date | None, date | None]:
    method = po.shipping_method
    if method is None:
        return computed_window(po.order_date, 0, None, None)
    return computed_window(
        _po_base_date(po),
        effective_lead_time(po).days,
        method.transit_days_min,
        method.transit_days_max,
    )


def assign_po_eta(po: tables.PurchaseOrder) -> None:
    earliest, latest = computed_po_eta(po)
    po.eta_earliest_date = earliest
    po.eta_latest_date = latest


def committed_eta_latest(po: tables.PurchaseOrder) -> date | None:
    if po.status != PurchaseOrderStatus.DRAFT:
        return committed_latest(po.status, po.order_date, po.eta_latest_date, 0, None)
    method = po.shipping_method
    transit_max = None if method is None else method.transit_days_max
    lead_days = 0 if method is None else effective_lead_time(po).days
    return committed_latest(
        po.status,
        po.order_date,
        po.eta_latest_date,
        lead_days,
        transit_max,
    )


def shipment_eta_dates(shipped_date: date, method: tables.ShippingMethod) -> tuple[date, date]:
    return (
        shipped_date + timedelta(days=method.transit_days_min),
        shipped_date + timedelta(days=method.transit_days_max),
    )


def _eta_dates(po: tables.PurchaseOrder) -> tuple[date | None, date | None]:
    if po.status == PurchaseOrderStatus.DRAFT:
        return computed_po_eta(po)
    return po.eta_earliest_date, po.eta_latest_date


def goods_receipt_summary_out(
    receipt: tables.GoodsReceipt,
    po_number: str,
) -> schemas.GoodsReceiptSummary:
    return schemas.GoodsReceiptSummary(
        id=receipt.id,
        receipt_number=receipt.receipt_number,
        purchase_order_id=receipt.purchase_order_id,
        po_number=po_number,
        warehouse_id=receipt.warehouse_id,
        received_at=receipt.received_at,
        delivered_date=receipt.delivered_date,
        received_by=receipt.received_by,
        total_quantity=sum(line.quantity for line in receipt.lines),
        inspection_mode=receipt.inspection_mode,
    )


def goods_receipt_out(receipt: tables.GoodsReceipt) -> schemas.GoodsReceipt:
    summary = goods_receipt_summary_out(receipt, receipt.purchase_order.po_number)
    lines = [
        schemas.GoodsReceiptLine(
            id=line.id,
            purchase_order_line_id=line.purchase_order_line_id,
            product_id=line.product_id,
            product_sku=line.product.sku,
            product_name=line.product.name,
            quantity=line.quantity,
            quantity_rejected=line.quantity_rejected,
            quantity_accepted=line.quantity - line.quantity_rejected,
            sample_quantity=line.sample_quantity,
            sample_defects=line.sample_defects,
        )
        for line in sorted(receipt.lines, key=lambda line: line.id)
    ]
    corrections = [
        schemas.GoodsReceiptCorrection(
            id=item.id,
            goods_receipt_line_id=item.goods_receipt_line_id,
            kind=item.kind,
            quantity=item.quantity,
            reason=item.reason,
            created_by_display_name=item.created_by.display_name,
            created_at=item.created_at,
        )
        for line in receipt.lines
        for item in line.corrections
    ]
    corrections.sort(key=lambda item: item.id)
    return schemas.GoodsReceipt(
        **summary.model_dump(),
        notes=receipt.notes,
        shipment_id=receipt.shipment_id,
        lines=lines,
        corrections=corrections,
    )


def purchase_order_out(po: tables.PurchaseOrder) -> schemas.PurchaseOrder:
    summary = purchase_order_summary_out(po)
    receipts = sorted(po.receipts, key=lambda receipt: receipt.id, reverse=True)
    shipments = _shipments_for(po)
    in_transit = _in_transit_by_line(shipments)
    lead = effective_lead_time(po)
    current_earliest, current_latest, current_source = order_current_eta(po, shipments)
    return schemas.PurchaseOrder(
        **summary.model_dump(),
        notes=po.notes,
        submitted_at=po.submitted_at,
        submitted_by=None if po.submitted_by_user is None else po.submitted_by_user.display_name,
        cancelled_at=po.cancelled_at,
        updated_at=po.updated_at,
        lead_time_days=lead.days,
        lead_time_source=lead.source,
        current_eta_earliest_date=current_earliest,
        current_eta_latest_date=current_latest,
        current_eta_source=current_source,
        lines=[
            purchase_order_line_out(po, line, in_transit.get(line.id, 0), shipments)
            for line in sorted(po.lines, key=lambda line: line.line_no)
        ],
        receipts=[goods_receipt_summary_out(receipt, po.po_number) for receipt in receipts],
        shipments=[shipment_summary_out(row) for row in shipments],
    )


def approved_supplier_out(row: tables.ApprovedSupplier) -> schemas.ApprovedSupplier:
    return schemas.ApprovedSupplier(
        id=row.id,
        product_id=row.product_id,
        product_sku=row.product.sku,
        product_name=row.product.name,
        supplier_id=row.supplier_id,
        supplier_name=row.supplier.name,
        unit_price=row.unit_price,
        lead_time_days=resolve_lead_time(
            row.supplier,
            row.product_id,
            row.shipping_method_id,
        ).days,
        min_order_qty=row.min_order_qty,
        shipping_method_id=row.shipping_method_id,
        shipping_method_name=None if row.shipping_method is None else row.shipping_method.name,
        is_active=row.is_active,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def shipment_summary_out(row: tables.Shipment) -> schemas.ShipmentSummary:
    method = row.shipping_method
    return schemas.ShipmentSummary(
        id=row.id,
        shipment_number=row.shipment_number,
        purchase_order_id=row.purchase_order_id,
        po_number=row.purchase_order.po_number,
        supplier_id=row.supplier_id,
        supplier_name=row.supplier.name,
        shipping_method_id=row.shipping_method_id,
        shipping_method_name=method.name,
        status=row.status,
        shipped_date=row.shipped_date,
        eta_earliest_date=row.eta_earliest_date,
        eta_latest_date=row.eta_latest_date,
        tracking_ref=row.tracking_ref,
        created_at=row.created_at,
    )


def shipment_out(row: tables.Shipment) -> schemas.Shipment:
    summary = shipment_summary_out(row)
    lines = [
        schemas.ShipmentLine(
            id=line.id,
            purchase_order_line_id=line.purchase_order_line_id,
            product_id=line.purchase_order_line.product_id,
            product_sku=line.purchase_order_line.product.sku,
            product_name=line.purchase_order_line.product.name,
            quantity=line.quantity,
        )
        for line in sorted(row.lines, key=lambda line: line.id)
    ]
    return schemas.Shipment(
        **summary.model_dump(),
        notes=row.notes,
        updated_at=row.updated_at,
        lines=lines,
    )


def change_request_out(row: tables.PoChangeRequest) -> schemas.ChangeRequest:
    line = row.purchase_order_line
    if line is None or row.purchase_order_line_id is None:
        raise NotFoundError("change request not found")
    po = row.purchase_order
    return schemas.ChangeRequest(
        id=row.id,
        purchase_order_id=row.purchase_order_id,
        po_number=po.po_number,
        supplier_id=po.supplier_id,
        supplier_name=po.supplier.name,
        purchase_order_line_id=row.purchase_order_line_id,
        product_id=line.product_id,
        product_sku=line.product.sku,
        field=row.field,
        old_value=row.old_value,
        new_value=row.new_value,
        reason=row.reason,
        proposed_by_role=row.proposed_by_role,
        proposed_by_user_id=row.proposed_by_user_id,
        status=row.status,
        decided_by_user_id=row.decided_by_user_id,
        decided_at=row.decided_at,
        decision_note=row.decision_note,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def nonconformance_out(row: tables.Nonconformance) -> schemas.Nonconformance:
    receipt_line = row.goods_receipt_line
    receipt = receipt_line.goods_receipt
    return schemas.Nonconformance(
        id=row.id,
        ncr_number=row.ncr_number,
        goods_receipt_line_id=row.goods_receipt_line_id,
        goods_receipt_id=receipt.id,
        receipt_number=receipt.receipt_number,
        purchase_order_id=receipt.purchase_order_id,
        po_number=receipt.purchase_order.po_number,
        supplier_id=row.supplier_id,
        supplier_name=row.supplier.name,
        product_id=receipt_line.product_id,
        product_sku=receipt_line.product.sku,
        quantity=row.quantity,
        rejection_reason=(
            None
            if row.rejection_reason is None
            else schemas.RejectionReasonRef(
                code=row.rejection_reason.code,
                name=row.rejection_reason.name,
            )
        ),
        reason=row.reason,
        status=row.status,
        supplier_response=row.supplier_response,
        responded_at=row.responded_at,
        closed_at=row.closed_at,
        created_at=row.created_at,
    )


def certificate_status(expires_on: date, today: date | None = None) -> schemas.CertificateStatus:
    current = taipei_today() if today is None else today
    if expires_on < current:
        return schemas.CertificateStatus.EXPIRED
    if expires_on <= current + timedelta(days=30):
        return schemas.CertificateStatus.EXPIRING
    return schemas.CertificateStatus.VALID


def supplier_certificate_out(row: tables.SupplierCertificate) -> schemas.SupplierCertificate:
    return schemas.SupplierCertificate(
        id=row.id,
        supplier_id=row.supplier_id,
        supplier_name=row.supplier.name,
        cert_type=row.cert_type,
        identifier=row.identifier,
        issued_on=row.issued_on,
        expires_on=row.expires_on,
        status=certificate_status(row.expires_on),
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _shipments_for(po: tables.PurchaseOrder) -> list[tables.Shipment]:
    session = object_session(po)
    if session is None:
        return []
    rows = session.scalars(
        select(tables.Shipment)
        .where(tables.Shipment.purchase_order_id == po.id)
        .options(
            joinedload(tables.Shipment.shipping_method),
            joinedload(tables.Shipment.supplier),
            joinedload(tables.Shipment.purchase_order),
            selectinload(tables.Shipment.lines),
        )
        .order_by(tables.Shipment.id.desc())
    ).all()
    return list(rows)


def _in_transit_by_line(shipments: list[tables.Shipment]) -> dict[int, int]:
    totals: dict[int, int] = {}
    for shipment in shipments:
        if shipment.status != ShipmentStatus.IN_TRANSIT:
            continue
        for line in shipment.lines:
            current = totals.get(line.purchase_order_line_id, 0)
            totals[line.purchase_order_line_id] = current + line.quantity
    return totals
