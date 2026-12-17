from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session, joinedload, selectinload

from app import schemas
from app.errors import ConflictError, NotFoundError
from app.models import tables
from app.models.enums import (
    CorrectionKind,
    InspectionMode,
    MovementType,
    PurchaseOrderStatus,
    ShipmentStatus,
)
from app.services import receiving_modes
from app.services.access import scoped_supplier_id
from app.services.filters import apply_filters, one_of
from app.services.nonconformances import insert_nonconformance
from app.services.numbering import format_receipt_number, temporary_document_number
from app.services.pagination import page, paginate_scalars
from app.services.presenters import goods_receipt_out, goods_receipt_summary_out
from app.services.rejection_reasons import require_active_reason
from app.services.transactions import write_transaction

_RECEIPT_OPTIONS = (
    joinedload(tables.GoodsReceipt.purchase_order),
    selectinload(tables.GoodsReceipt.lines).joinedload(tables.GoodsReceiptLine.product),
    selectinload(tables.GoodsReceipt.lines)
    .selectinload(tables.GoodsReceiptLine.corrections)
    .joinedload(tables.GoodsReceiptCorrection.created_by),
)

_RECEIVABLE = (PurchaseOrderStatus.SUBMITTED, PurchaseOrderStatus.PARTIALLY_RECEIVED)
_TAIPEI = ZoneInfo("Asia/Taipei")


def list_goods_receipts(
    session: Session,
    user: tables.User,
    purchase_order_id: list[int] | None,
    warehouse_id: list[int] | None,
    limit: int,
    offset: int,
) -> schemas.Page[schemas.GoodsReceiptSummary]:
    statement = select(tables.GoodsReceipt).options(
        joinedload(tables.GoodsReceipt.purchase_order),
        selectinload(tables.GoodsReceipt.lines),
    )
    scope = scoped_supplier_id(user)
    if scope is not None:
        statement = statement.where(
            tables.GoodsReceipt.purchase_order.has(tables.PurchaseOrder.supplier_id == scope)
        )
    statement = apply_filters(
        statement,
        [
            one_of(tables.GoodsReceipt.purchase_order_id, purchase_order_id),
            one_of(tables.GoodsReceipt.warehouse_id, warehouse_id),
        ],
    )
    rows, total = paginate_scalars(
        session,
        statement,
        limit=limit,
        offset=offset,
        order_by=(tables.GoodsReceipt.id.desc(),),
    )
    return page(
        [goods_receipt_summary_out(row, row.purchase_order.po_number) for row in rows],
        total,
        limit=limit,
        offset=offset,
    )


def get_goods_receipt(
    session: Session,
    user: tables.User,
    goods_receipt_id: int,
) -> schemas.GoodsReceipt:
    statement = (
        select(tables.GoodsReceipt)
        .where(tables.GoodsReceipt.id == goods_receipt_id)
        .options(*_RECEIPT_OPTIONS)
    )
    scope = scoped_supplier_id(user)
    if scope is not None:
        statement = statement.where(
            tables.GoodsReceipt.purchase_order.has(tables.PurchaseOrder.supplier_id == scope)
        )
    receipt = session.scalar(statement)
    if receipt is None:
        raise NotFoundError("goods receipt not found")
    return goods_receipt_out(receipt)


def create_goods_receipt(
    session: Session,
    user: tables.User,
    purchase_order_id: int,
    payload: schemas.GoodsReceiptCreate,
) -> schemas.GoodsReceipt:
    with write_transaction(session):
        return _receive(session, user, purchase_order_id, payload)


def _receive(
    session: Session,
    user: tables.User,
    purchase_order_id: int,
    payload: schemas.GoodsReceiptCreate,
) -> schemas.GoodsReceipt:
    po = session.scalar(
        select(tables.PurchaseOrder)
        .where(tables.PurchaseOrder.id == purchase_order_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if po is None:
        raise NotFoundError("purchase order not found")
    if po.status not in _RECEIVABLE:
        raise ConflictError("invalid_status", "purchase order cannot be received")
    now = datetime.now(UTC)
    delivered = _delivered_date(po, payload.delivered_date, now)
    locked_lines = session.scalars(
        select(tables.PurchaseOrderLine)
        .where(tables.PurchaseOrderLine.purchase_order_id == po.id)
        .order_by(tables.PurchaseOrderLine.id)
        .with_for_update()
    ).all()
    by_id = {line.id: line for line in locked_lines}
    for input_line in payload.lines:
        if input_line.purchase_order_line_id not in by_id:
            raise ConflictError("line_not_on_order", "line is not on this purchase order")
    for input_line in payload.lines:
        row = by_id[input_line.purchase_order_line_id]
        accepted = input_line.quantity - input_line.quantity_rejected
        remaining = row.quantity_ordered - row.quantity_received
        if accepted > remaining:
            raise ConflictError("over_receipt", "quantity exceeds remaining")
    shipment = _in_transit_shipment(session, po.id, payload.shipment_id)
    resolved = receiving_modes.resolved_mode_for_supplier(session, user, po.supplier_id)
    if not receiving_modes.mode_is_allowed(payload.inspection_mode, resolved):
        raise ConflictError(
            "inspection_mode_not_allowed",
            "inspection mode is looser than the resolved mode",
        )
    if payload.inspection_mode == InspectionMode.SKIP:
        _require_skip_quantities(session, shipment, payload)
    coded_lines: list[tuple[schemas.GoodsReceiptLineInput, int | None, str | None]] = []
    for input_line in payload.lines:
        if input_line.quantity_rejected > 0:
            reason, note = require_active_reason(
                session,
                input_line.rejection_reason_id,
                input_line.rejection_note,
            )
            coded_lines.append((input_line, reason.id, note))
        else:
            coded_lines.append((input_line, None, None))
    product_ids = [by_id[line.purchase_order_line_id].product_id for line in payload.lines]
    products = session.scalars(
        select(tables.Product).where(tables.Product.id.in_(product_ids))
    ).all()
    product_by_id = {product.id: product for product in products}
    receipt = tables.GoodsReceipt(
        receipt_number=temporary_document_number(),
        purchase_order=po,
        warehouse_id=po.warehouse_id,
        received_at=now,
        delivered_date=delivered,
        received_by=user.display_name,
        received_by_user_id=user.id,
        notes=payload.notes,
        shipment=shipment,
        inspection_mode=payload.inspection_mode,
        created_at=now,
    )
    session.add(receipt)
    session.flush()
    receipt.receipt_number = format_receipt_number(receipt.id, now)
    for input_line, rejection_reason_id, rejection_note in coded_lines:
        po_line = by_id[input_line.purchase_order_line_id]
        product = product_by_id[po_line.product_id]
        accepted = input_line.quantity - input_line.quantity_rejected
        gr_line = tables.GoodsReceiptLine(
            purchase_order_line=po_line,
            product=product,
            quantity=input_line.quantity,
            quantity_rejected=input_line.quantity_rejected,
            sample_quantity=input_line.sample_quantity,
            sample_defects=input_line.sample_defects,
        )
        receipt.lines.append(gr_line)
        session.flush()
        if accepted > 0:
            balance_after = _add_on_hand(session, product.id, po.warehouse_id, accepted)
            session.add(
                tables.InventoryMovement(
                    product_id=product.id,
                    warehouse_id=po.warehouse_id,
                    movement_type=MovementType.RECEIPT,
                    quantity=accepted,
                    balance_after=balance_after,
                    goods_receipt_line=gr_line,
                    created_at=now,
                )
            )
        po_line.quantity_received += accepted
        if input_line.quantity_rejected > 0:
            insert_nonconformance(
                session,
                goods_receipt_line=gr_line,
                supplier=po.supplier,
                quantity=input_line.quantity_rejected,
                reason=rejection_note,
                rejection_reason_id=rejection_reason_id,
                created_by_user_id=user.id,
                now=now,
            )
    if shipment is not None:
        shipment.status = ShipmentStatus.RECEIVED
        shipment.updated_at = now
    fully_received = all(line.quantity_received == line.quantity_ordered for line in locked_lines)
    po.status = (
        PurchaseOrderStatus.RECEIVED if fully_received else PurchaseOrderStatus.PARTIALLY_RECEIVED
    )
    po.updated_at = now
    session.flush()
    return goods_receipt_out(receipt)


def _delivered_date(
    po: tables.PurchaseOrder,
    requested: date | None,
    now: datetime,
) -> date:
    today = _taipei_date(now)
    delivered = today if requested is None else requested
    submit_day = po.order_date if po.submitted_at is None else _taipei_date(po.submitted_at)
    if delivered > today or delivered < submit_day:
        raise ConflictError(
            "invalid_delivered_date",
            "delivered date must be on or after the submit date and on or before today",
        )
    return delivered


def _taipei_date(moment: datetime) -> date:
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return moment.astimezone(_TAIPEI).date()


def _in_transit_shipment(
    session: Session,
    purchase_order_id: int,
    shipment_id: int | None,
) -> tables.Shipment | None:
    if shipment_id is None:
        return None
    shipment = session.scalar(
        select(tables.Shipment)
        .where(
            tables.Shipment.id == shipment_id,
            tables.Shipment.purchase_order_id == purchase_order_id,
            tables.Shipment.status == ShipmentStatus.IN_TRANSIT.value,
        )
        .with_for_update()
    )
    if shipment is None:
        raise ConflictError(
            "invalid_shipment",
            "shipment is not an in-transit shipment of this purchase order",
        )
    return shipment


def create_goods_receipt_correction(
    session: Session,
    user: tables.User,
    goods_receipt_id: int,
    payload: schemas.GoodsReceiptCorrectionCreate,
) -> schemas.GoodsReceipt:
    with write_transaction(session):
        return _correct(session, user, goods_receipt_id, payload)


def _correct(
    session: Session,
    user: tables.User,
    goods_receipt_id: int,
    payload: schemas.GoodsReceiptCorrectionCreate,
) -> schemas.GoodsReceipt:
    receipt = session.scalar(
        select(tables.GoodsReceipt).where(tables.GoodsReceipt.id == goods_receipt_id)
    )
    if receipt is None:
        raise NotFoundError("goods receipt not found")
    wanted = [line.goods_receipt_line_id for line in payload.lines]
    locked_lines = session.scalars(
        select(tables.GoodsReceiptLine)
        .where(tables.GoodsReceiptLine.id.in_(wanted))
        .order_by(tables.GoodsReceiptLine.id)
        .with_for_update()
    ).all()
    by_line = {line.id: line for line in locked_lines}
    if len(by_line) != len(wanted) or any(
        by_line[item].goods_receipt_id != receipt.id for item in wanted
    ):
        raise NotFoundError("goods receipt line not found")
    po_lines = session.scalars(
        select(tables.PurchaseOrderLine)
        .where(tables.PurchaseOrderLine.purchase_order_id == receipt.purchase_order_id)
        .order_by(tables.PurchaseOrderLine.id)
        .with_for_update()
    ).all()
    po = session.scalar(
        select(tables.PurchaseOrder)
        .where(tables.PurchaseOrder.id == receipt.purchase_order_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if po is None:
        raise NotFoundError("purchase order not found")
    supplier = session.get(tables.Supplier, po.supplier_id)
    if supplier is None:
        raise NotFoundError("supplier not found")
    product_ids = sorted({by_line[item.goods_receipt_line_id].product_id for item in payload.lines})
    balances: dict[int, tables.InventoryBalance | None] = {}
    for product_id in product_ids:
        balances[product_id] = session.scalar(
            select(tables.InventoryBalance)
            .where(
                tables.InventoryBalance.product_id == product_id,
                tables.InventoryBalance.warehouse_id == receipt.warehouse_id,
            )
            .with_for_update()
        )
    if receipt.inspection_mode == InspectionMode.FULL:
        raise ConflictError("correction_not_allowed", "full receipts cannot be corrected")
    needed: dict[int, int] = {}
    for item in payload.lines:
        row = by_line[item.goods_receipt_line_id]
        accepted = row.quantity - row.quantity_rejected
        if item.quantity > accepted:
            raise ConflictError(
                "correction_exceeds_accepted",
                "correction exceeds the accepted quantity",
            )
        if (
            item.kind == CorrectionKind.SHORTAGE
            and row.sample_quantity is not None
            and row.quantity - item.quantity < row.sample_quantity
        ):
            raise ConflictError(
                "correction_exceeds_accepted",
                "shortage would drop quantity below the recorded sample",
            )
        needed[row.product_id] = needed.get(row.product_id, 0) + item.quantity
    for product_id, quantity in needed.items():
        balance = balances[product_id]
        on_hand = 0 if balance is None else balance.quantity_on_hand
        if on_hand < quantity:
            raise ConflictError(
                "insufficient_on_hand", "on-hand quantity is less than the correction"
            )
    now = datetime.now(UTC)
    coded_corrections: list[tuple[int, str | None] | None] = []
    for item in payload.lines:
        if item.kind != CorrectionKind.REJECTION:
            coded_corrections.append(None)
            continue
        reason, note = require_active_reason(session, item.rejection_reason_id, item.reason)
        coded_corrections.append((reason.id, note))
    po_by_id = {line.id: line for line in po_lines}
    for item, coded in zip(payload.lines, coded_corrections, strict=True):
        row = by_line[item.goods_receipt_line_id]
        quantity = item.quantity
        reason = None if item.reason is None or item.reason.strip() == "" else item.reason.strip()
        nonconformance_id = None
        if item.kind == CorrectionKind.REJECTION:
            if coded is None:
                raise ConflictError(
                    "invalid_rejection_reason",
                    "rejection reason is missing or inactive",
                )
            rejection_reason_id, reason = coded
            row.quantity_rejected += quantity
            nonconformance = insert_nonconformance(
                session,
                goods_receipt_line=row,
                supplier=supplier,
                quantity=quantity,
                reason=reason,
                rejection_reason_id=rejection_reason_id,
                created_by_user_id=user.id,
                now=now,
            )
            nonconformance_id = nonconformance.id
        else:
            row.quantity -= quantity
        po_line = po_by_id[row.purchase_order_line_id]
        po_line.quantity_received -= quantity
        balance = balances[row.product_id]
        if balance is None:
            raise ConflictError(
                "insufficient_on_hand", "on-hand quantity is less than the correction"
            )
        balance.quantity_on_hand -= quantity
        balance.updated_at = now
        session.flush()
        correction = tables.GoodsReceiptCorrection(
            goods_receipt_line=row,
            kind=item.kind,
            quantity=quantity,
            reason=reason,
            nonconformance_id=nonconformance_id,
            created_by=user,
            created_at=now,
        )
        session.add(correction)
        session.flush()
        session.add(
            tables.InventoryMovement(
                product_id=row.product_id,
                warehouse_id=receipt.warehouse_id,
                movement_type=MovementType.RECEIPT_CORRECTION,
                quantity=-quantity,
                balance_after=balance.quantity_on_hand,
                goods_receipt_correction=correction,
                note=f"{receipt.receipt_number} {item.kind.value}",
                created_at=now,
            )
        )
    fully_received = all(line.quantity_received == line.quantity_ordered for line in po_lines)
    if po.status == PurchaseOrderStatus.RECEIVED and not fully_received:
        po.status = PurchaseOrderStatus.PARTIALLY_RECEIVED
    po.updated_at = now
    session.flush()
    loaded = session.scalar(
        select(tables.GoodsReceipt)
        .where(tables.GoodsReceipt.id == receipt.id)
        .options(*_RECEIPT_OPTIONS)
        .execution_options(populate_existing=True)
    )
    if loaded is None:
        raise NotFoundError("goods receipt not found")
    return goods_receipt_out(loaded)


def _require_skip_quantities(
    session: Session,
    shipment: tables.Shipment | None,
    payload: schemas.GoodsReceiptCreate,
) -> None:
    if shipment is None:
        raise ConflictError(
            "skip_requires_shipment_quantities",
            "skip receipt requires an in-transit shipment",
        )
    rows = session.scalars(
        select(tables.ShipmentLine).where(tables.ShipmentLine.shipment_id == shipment.id)
    ).all()
    expected = {row.purchase_order_line_id: row.quantity for row in rows}
    actual = {line.purchase_order_line_id: line.quantity for line in payload.lines}
    rejected = any(line.quantity_rejected != 0 for line in payload.lines)
    if rejected or actual != expected:
        raise ConflictError(
            "skip_requires_shipment_quantities",
            "skip receipt lines must match the shipment quantities with no rejections",
        )


def _add_on_hand(session: Session, product_id: int, warehouse_id: int, quantity: int) -> int:
    insert_stmt = pg_insert(tables.InventoryBalance).values(
        product_id=product_id,
        warehouse_id=warehouse_id,
        quantity_on_hand=quantity,
    )
    statement = insert_stmt.on_conflict_do_update(
        constraint="uq_inventory_balances_product_id_warehouse_id",
        set_={
            "quantity_on_hand": tables.InventoryBalance.quantity_on_hand + quantity,
            "updated_at": func.now(),
        },
    ).returning(tables.InventoryBalance.quantity_on_hand)
    return int(session.execute(statement).scalar_one())
