from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app import schemas
from app.errors import ConflictError, ForbiddenError, NotFoundError
from app.models import tables
from app.models.enums import PurchaseOrderStatus, ShipmentStatus
from app.services.access import is_satellite, scoped_supplier_id
from app.services.filters import apply_filters, one_of
from app.services.numbering import format_shipment_number, temporary_document_number
from app.services.pagination import page, paginate_scalars
from app.services.presenters import (
    shipment_eta_dates,
    shipment_out,
    shipment_summary_out,
    taipei_today,
)
from app.services.purchase_orders import visible_purchase_order
from app.services.transactions import write_transaction

_OPEN = (PurchaseOrderStatus.SUBMITTED, PurchaseOrderStatus.PARTIALLY_RECEIVED)

_SUMMARY_OPTIONS = (
    joinedload(tables.Shipment.purchase_order),
    joinedload(tables.Shipment.supplier),
    joinedload(tables.Shipment.shipping_method),
)

_DETAIL_OPTIONS = (
    *_SUMMARY_OPTIONS,
    selectinload(tables.Shipment.lines)
    .joinedload(tables.ShipmentLine.purchase_order_line)
    .joinedload(tables.PurchaseOrderLine.product),
)


def list_shipments(
    session: Session,
    user: tables.User,
    purchase_order_id: list[int] | None,
    supplier_id: list[int] | None,
    shipping_method_id: list[int] | None,
    status: list[schemas.ShipmentStatus] | None,
    limit: int,
    offset: int,
) -> schemas.Page[schemas.ShipmentSummary]:
    statement = select(tables.Shipment).options(*_SUMMARY_OPTIONS)
    scope = scoped_supplier_id(user)
    if scope is not None:
        statement = statement.where(tables.Shipment.supplier_id == scope)
    statement = apply_filters(
        statement,
        [
            one_of(tables.Shipment.purchase_order_id, purchase_order_id),
            one_of(tables.Shipment.supplier_id, supplier_id),
            one_of(tables.Shipment.shipping_method_id, shipping_method_id),
            one_of(tables.Shipment.status, status),
        ],
    )
    rows, total = paginate_scalars(
        session,
        statement,
        limit=limit,
        offset=offset,
        order_by=(tables.Shipment.id.desc(),),
    )
    return page([shipment_summary_out(row) for row in rows], total, limit=limit, offset=offset)


def create_shipment(
    session: Session,
    user: tables.User,
    purchase_order_id: int,
    payload: schemas.ShipmentCreate,
) -> schemas.Shipment:
    with write_transaction(session):
        po = visible_purchase_order(
            session,
            user,
            purchase_order_id,
            satellite_only=True,
            lock=True,
        )
        if po.status not in _OPEN:
            raise ConflictError("invalid_status", "purchase order cannot be shipped")
        method = session.get(tables.ShippingMethod, payload.shipping_method_id)
        if method is None:
            raise NotFoundError("shipping method not found")
        if not method.is_active:
            raise ConflictError("inactive_shipping_method", "shipping method is inactive")
        if payload.shipped_date > taipei_today():
            raise ConflictError("invalid_shipped_date", "shipped date is after today")
        locked_lines = session.scalars(
            select(tables.PurchaseOrderLine)
            .where(tables.PurchaseOrderLine.purchase_order_id == po.id)
            .options(joinedload(tables.PurchaseOrderLine.product))
            .with_for_update(of=tables.PurchaseOrderLine)
            .execution_options(populate_existing=True)
        ).all()
        by_id = {line.id: line for line in locked_lines}
        for input_line in payload.lines:
            if input_line.purchase_order_line_id not in by_id:
                raise ConflictError("line_not_on_order", "line is not on this purchase order")
        in_transit = _in_transit_quantities(
            session,
            [line.purchase_order_line_id for line in payload.lines],
        )
        for input_line in payload.lines:
            row = by_id[input_line.purchase_order_line_id]
            already = in_transit.get(row.id, 0)
            remaining = row.quantity_ordered - row.quantity_received
            if input_line.quantity + already > remaining:
                raise ConflictError("over_shipment", "shipment quantity exceeds the open balance")
        now = datetime.now(UTC)
        earliest, latest = shipment_eta_dates(payload.shipped_date, method)
        shipment = tables.Shipment(
            shipment_number=temporary_document_number(),
            purchase_order=po,
            supplier=po.supplier,
            shipping_method=method,
            status=ShipmentStatus.IN_TRANSIT,
            shipped_date=payload.shipped_date,
            eta_earliest_date=earliest,
            eta_latest_date=latest,
            tracking_ref=payload.tracking_ref,
            notes=payload.notes,
            created_by=user,
            created_at=now,
            updated_at=now,
        )
        for input_line in payload.lines:
            shipment.lines.append(
                tables.ShipmentLine(
                    purchase_order_line=by_id[input_line.purchase_order_line_id],
                    quantity=input_line.quantity,
                )
            )
        session.add(shipment)
        session.flush()
        shipment.shipment_number = format_shipment_number(shipment.id, now)
        return shipment_out(shipment)


def get_shipment(
    session: Session,
    user: tables.User,
    shipment_id: int,
) -> schemas.Shipment:
    return shipment_out(_visible_shipment(session, user, shipment_id, lock=False))


def cancel_shipment(
    session: Session,
    user: tables.User,
    shipment_id: int,
) -> schemas.Shipment:
    with write_transaction(session):
        row = _visible_shipment(session, user, shipment_id, lock=True)
        if not is_satellite(user):
            raise ForbiddenError("Satellite role required")
        if row.status != ShipmentStatus.IN_TRANSIT:
            raise ConflictError("invalid_status", "shipment cannot be cancelled")
        row.status = ShipmentStatus.CANCELLED
        row.updated_at = datetime.now(UTC)
        session.flush()
        return shipment_out(row)


def _visible_shipment(
    session: Session,
    user: tables.User,
    shipment_id: int,
    *,
    lock: bool,
) -> tables.Shipment:
    statement = (
        select(tables.Shipment).where(tables.Shipment.id == shipment_id).options(*_DETAIL_OPTIONS)
    )
    scope = scoped_supplier_id(user)
    if scope is not None:
        statement = statement.where(tables.Shipment.supplier_id == scope)
    if lock:
        statement = statement.with_for_update(of=tables.Shipment).execution_options(
            populate_existing=True
        )
    row = session.scalar(statement)
    if row is None:
        raise NotFoundError("shipment not found")
    return row


def _in_transit_quantities(session: Session, line_ids: list[int]) -> dict[int, int]:
    rows = session.execute(
        select(
            tables.ShipmentLine.purchase_order_line_id,
            func.coalesce(func.sum(tables.ShipmentLine.quantity), 0),
        )
        .join(tables.Shipment, tables.Shipment.id == tables.ShipmentLine.shipment_id)
        .where(
            tables.ShipmentLine.purchase_order_line_id.in_(line_ids),
            tables.Shipment.status == ShipmentStatus.IN_TRANSIT.value,
        )
        .group_by(tables.ShipmentLine.purchase_order_line_id)
    ).all()
    return {int(line_id): int(quantity) for line_id, quantity in rows}
