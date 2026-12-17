import random
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models import tables
from app.models.enums import MovementType, NonconformanceStatus, PurchaseOrderStatus, ShipmentStatus
from app.services.lead_times import upsert_stored_lead_time
from app.services.numbering import (
    format_ncr_number,
    format_po_number,
    format_receipt_number,
    format_shipment_number,
    temporary_document_number,
)
from app.services.presenters import assign_po_eta, shipment_eta_dates

WINDOW_START = date(2026, 3, 1)
WINDOW_END = date(2026, 11, 30)
ANCHOR = date(2026, 12, 9)
MARKER_NOTES = "seed-history-v1"
MARKER_DAY = date(2026, 3, 1)
HISTORY_COUNT = 150
ORDER_QUANTITY = 10
OPEN_PROMISE_DAYS = 7
OPEN_SHIP_OFFSET = 2
HISTORY_SKUS = (
    "SEAL-OR-025",
    "SEAL-OR-050",
    "SEAL-OR-100",
    "FAST-M8-25",
    "FAST-M8-NUT",
    "FAST-WASH-M8",
)
_USERNAMES = ("core", "sat-acme", "sat-harbor")
_CENT = Decimal("0.01")


@dataclass(frozen=True)
class SupplierProfile:
    code: str
    factor: Decimal
    approved_lead_time_days: int
    lead_days: tuple[int, ...]
    shipment_username: str
    closed_promise_offset: int | None
    replacement_n: int | None
    partial_orders: int
    partial_quantity: int
    partial_rejected: int


@dataclass(frozen=True)
class ReceiptShape:
    quantity: int
    rejected: int


@dataclass(frozen=True)
class ShipmentPlan:
    quantity: int
    shipped: date
    status: ShipmentStatus


@dataclass(frozen=True)
class ReceiptPlan:
    quantity: int
    rejected: int
    received: date


@dataclass(frozen=True)
class DefaultRejectionReason:
    code: str
    name: str
    requires_note: bool
    is_active: bool
    sort_order: int


DEFAULT_REJECTION_REASONS = (
    DefaultRejectionReason(
        code="DMG",
        name="破損",
        requires_note=False,
        is_active=True,
        sort_order=10,
    ),
    DefaultRejectionReason(
        code="WRONG",
        name="錯料",
        requires_note=False,
        is_active=True,
        sort_order=20,
    ),
    DefaultRejectionReason(
        code="OVER",
        name="多送",
        requires_note=False,
        is_active=True,
        sort_order=30,
    ),
    DefaultRejectionReason(
        code="QUAL",
        name="品質不良",
        requires_note=False,
        is_active=True,
        sort_order=40,
    ),
    DefaultRejectionReason(
        code="OTHER",
        name="其他",
        requires_note=True,
        is_active=True,
        sort_order=90,
    ),
)


PROFILES = (
    SupplierProfile(
        "ACME",
        Decimal("0.90"),
        14,
        (13, 14, 15),
        "sat-acme",
        None,
        0,
        0,
        0,
        0,
    ),
    SupplierProfile(
        "HARBOR",
        Decimal("1.40"),
        5,
        (4, 5, 6),
        "sat-harbor",
        None,
        1,
        0,
        0,
        0,
    ),
    SupplierProfile(
        "NORTH",
        Decimal("1.10"),
        21,
        (8, 10, 12, 14, 16, 18, 20, 22, 24, 26, 28, 30, 32),
        "core",
        7,
        2,
        0,
        0,
        0,
    ),
    SupplierProfile(
        "ORBIT",
        Decimal("1.20"),
        35,
        (29, 30, 31),
        "core",
        None,
        None,
        0,
        0,
        0,
    ),
    SupplierProfile(
        "LINEN",
        Decimal("1.00"),
        12,
        (10, 11, 12, 13, 14),
        "core",
        None,
        None,
        20,
        6,
        2,
    ),
)
_REPLACEMENT = (ReceiptShape(ORDER_QUANTITY, 1), ReceiptShape(1, 0))
_METHOD_BY_SUPPLIER = {
    "ACME": "TRUCK",
    "HARBOR": "COURIER",
    "NORTH": "SEA",
    "ORBIT": "AIR",
    "LINEN": "TRUCK",
}


def _ensure_default_rejection_reasons(session: Session) -> None:
    present = set(session.scalars(select(tables.RejectionReason.code)).all())
    missing = tuple(spec for spec in DEFAULT_REJECTION_REASONS if spec.code not in present)
    if not missing:
        return
    now = datetime.now(UTC)
    for spec in missing:
        session.add(
            tables.RejectionReason(
                code=spec.code,
                name=spec.name,
                requires_note=spec.requires_note,
                is_active=spec.is_active,
                sort_order=spec.sort_order,
                created_at=now,
                updated_at=now,
            )
        )
    session.flush()


def seed_history(session: Session) -> tuple[int, int]:
    _ensure_default_rejection_reasons(session)
    if _marker_id(session) is not None:
        return 0, _history_count(session)
    suppliers = tuple(_require_supplier(session, profile.code) for profile in PROFILES)
    products = tuple(_require_product(session, sku) for sku in HISTORY_SKUS)
    warehouse = _require_warehouse(session, "WH-TPE")
    truck = _require_method(session, "TRUCK")
    methods = {code: _require_method(session, code) for code in set(_METHOD_BY_SUPPLIER.values())}
    users = {name: _require_user(session, name) for name in _USERNAMES}
    prices = _upsert_approved(session, suppliers, products, methods)
    core = users["core"]
    rng = random.Random(20261210)
    for n in range(HISTORY_COUNT):
        tracking_ref = f"TRK-{rng.randrange(100000):05d}"
        _seed_history_order(
            session,
            n,
            tracking_ref,
            suppliers,
            products,
            warehouse,
            truck,
            users,
            prices,
            core,
        )
    _seed_marker(session, suppliers, products, warehouse, truck, users, prices, core)
    _recompute_balances(session, warehouse.id)
    session.flush()
    return HISTORY_COUNT + 1, 0


def _marker_id(session: Session) -> int | None:
    return session.scalar(
        select(tables.PurchaseOrder.id).where(tables.PurchaseOrder.notes == MARKER_NOTES)
    )


def _history_count(session: Session) -> int:
    count = session.scalar(
        select(func.count())
        .select_from(tables.PurchaseOrder)
        .where(
            or_(
                tables.PurchaseOrder.notes == MARKER_NOTES,
                tables.PurchaseOrder.notes.like("history:%"),
            )
        )
    )
    return 0 if count is None else count


def _require_supplier(session: Session, code: str) -> tables.Supplier:
    row = session.scalar(select(tables.Supplier).where(tables.Supplier.code == code))
    if row is None:
        raise RuntimeError(f"missing supplier {code}")
    return row


def _require_product(session: Session, sku: str) -> tables.Product:
    row = session.scalar(select(tables.Product).where(tables.Product.sku == sku))
    if row is None:
        raise RuntimeError(f"missing product {sku}")
    return row


def _require_warehouse(session: Session, code: str) -> tables.Warehouse:
    row = session.scalar(select(tables.Warehouse).where(tables.Warehouse.code == code))
    if row is None:
        raise RuntimeError(f"missing warehouse {code}")
    return row


def _require_method(session: Session, code: str) -> tables.ShippingMethod:
    row = session.scalar(select(tables.ShippingMethod).where(tables.ShippingMethod.code == code))
    if row is None:
        raise RuntimeError(f"missing shipping method {code}")
    return row


def _require_user(session: Session, username: str) -> tables.User:
    row = session.scalar(select(tables.User).where(tables.User.username == username))
    if row is None:
        raise RuntimeError(f"missing user {username}")
    return row


def _upsert_approved(
    session: Session,
    suppliers: tuple[tables.Supplier, ...],
    products: tuple[tables.Product, ...],
    methods: dict[str, tables.ShippingMethod],
) -> dict[tuple[int, int], Decimal]:
    prices: dict[tuple[int, int], Decimal] = {}
    stamped = _at(MARKER_DAY, 0)
    for profile, supplier in zip(PROFILES, suppliers, strict=True):
        method = methods[_METHOD_BY_SUPPLIER[supplier.code]]
        for product in products:
            price = (product.standard_cost * profile.factor).quantize(_CENT)
            _upsert_approved_row(
                session,
                product,
                supplier,
                price,
                profile.approved_lead_time_days,
                stamped,
                method,
            )
            prices[(supplier.id, product.id)] = price
    return prices


def _upsert_approved_row(
    session: Session,
    product: tables.Product,
    supplier: tables.Supplier,
    price: Decimal,
    lead_time_days: int,
    stamped: datetime,
    method: tables.ShippingMethod,
) -> None:
    row = session.scalar(
        select(tables.ApprovedSupplier).where(
            tables.ApprovedSupplier.product_id == product.id,
            tables.ApprovedSupplier.supplier_id == supplier.id,
        )
    )
    if row is None:
        session.add(
            tables.ApprovedSupplier(
                product_id=product.id,
                supplier_id=supplier.id,
                shipping_method_id=method.id,
                unit_price=price,
                min_order_qty=1,
                is_active=True,
                created_at=stamped,
                updated_at=stamped,
            )
        )
        session.flush()
    else:
        changed = False
        if row.unit_price != price:
            row.unit_price = price
            changed = True
        if row.min_order_qty != 1:
            row.min_order_qty = 1
            changed = True
        if row.shipping_method_id != method.id:
            row.shipping_method_id = method.id
            changed = True
        if not row.is_active:
            row.is_active = True
            changed = True
        if changed:
            row.updated_at = stamped
    upsert_stored_lead_time(session, supplier, product, method, lead_time_days)


def _seed_history_order(
    session: Session,
    n: int,
    tracking_ref: str,
    suppliers: tuple[tables.Supplier, ...],
    products: tuple[tables.Product, ...],
    warehouse: tables.Warehouse,
    truck: tables.ShippingMethod,
    users: dict[str, tables.User],
    prices: dict[tuple[int, int], Decimal],
    core: tables.User,
) -> None:
    index = n % len(PROFILES)
    profile = PROFILES[index]
    supplier = suppliers[index]
    product = products[(n // len(PROFILES)) % len(products)]
    order_day = WINDOW_START + timedelta(days=(n * 5) % 250)
    lead = profile.lead_days[(n // len(PROFILES)) % len(profile.lead_days)]
    promised = _promised_day(n, order_day, lead, profile)
    shapes = _receipt_shapes(n, index, profile)
    status, received_qty = _status_and_received(shapes)
    shipments, receipts = _plans(order_day, lead, promised, shapes)
    _write_order(
        session,
        notes=f"history:{n}",
        supplier=supplier,
        product=product,
        warehouse=warehouse,
        method=truck,
        actor=users[profile.shipment_username],
        core=core,
        unit_cost=prices[(supplier.id, product.id)],
        quantity=ORDER_QUANTITY,
        order_day=order_day,
        promised=promised,
        status=status,
        received_qty=received_qty,
        shipments=shipments,
        receipts=receipts,
        tracking_ref=tracking_ref,
    )


def _seed_marker(
    session: Session,
    suppliers: tuple[tables.Supplier, ...],
    products: tuple[tables.Product, ...],
    warehouse: tables.Warehouse,
    truck: tables.ShippingMethod,
    users: dict[str, tables.User],
    prices: dict[tuple[int, int], Decimal],
    core: tables.User,
) -> None:
    supplier = suppliers[0]
    product = products[0]
    _write_order(
        session,
        notes=MARKER_NOTES,
        supplier=supplier,
        product=product,
        warehouse=warehouse,
        method=truck,
        actor=users[PROFILES[0].shipment_username],
        core=core,
        unit_cost=prices[(supplier.id, product.id)],
        quantity=1,
        order_day=MARKER_DAY,
        promised=MARKER_DAY,
        status=PurchaseOrderStatus.RECEIVED,
        received_qty=1,
        shipments=(ShipmentPlan(1, MARKER_DAY, ShipmentStatus.RECEIVED),),
        receipts=(ReceiptPlan(1, 0, MARKER_DAY),),
        tracking_ref=None,
    )


def _promised_day(n: int, order_day: date, lead: int, profile: SupplierProfile) -> date:
    if _open_late(n):
        return order_day + timedelta(days=OPEN_PROMISE_DAYS)
    if profile.closed_promise_offset is not None:
        return order_day + timedelta(days=profile.closed_promise_offset)
    return order_day + timedelta(days=lead)


def _open_late(n: int) -> bool:
    return n // len(PROFILES) == (HISTORY_COUNT // len(PROFILES)) - 1


def _receipt_shapes(
    n: int,
    index: int,
    profile: SupplierProfile,
) -> tuple[ReceiptShape, ...] | None:
    if _open_late(n):
        return None
    if profile.replacement_n is not None and n == profile.replacement_n:
        return _REPLACEMENT
    if profile.partial_orders > 0 and n < index + len(PROFILES) * profile.partial_orders:
        return (ReceiptShape(profile.partial_quantity, profile.partial_rejected),)
    return (ReceiptShape(ORDER_QUANTITY, 0),)


def _status_and_received(
    shapes: tuple[ReceiptShape, ...] | None,
) -> tuple[PurchaseOrderStatus, int]:
    if shapes is None:
        return PurchaseOrderStatus.SUBMITTED, 0
    received = 0
    for shape in shapes:
        received += _accepted(shape.quantity, shape.rejected)
    if received > ORDER_QUANTITY:
        raise RuntimeError("history receipt exceeds ordered quantity")
    if received < ORDER_QUANTITY:
        return PurchaseOrderStatus.PARTIALLY_RECEIVED, received
    return PurchaseOrderStatus.RECEIVED, received


def _plans(
    order_day: date,
    lead: int,
    promised: date,
    shapes: tuple[ReceiptShape, ...] | None,
) -> tuple[tuple[ShipmentPlan, ...], tuple[ReceiptPlan, ...]]:
    if order_day < WINDOW_START or order_day > WINDOW_END:
        raise RuntimeError("history order_date outside window")
    if shapes is None:
        shipped = order_day + timedelta(days=OPEN_SHIP_OFFSET)
        if shipped > ANCHOR or promised >= ANCHOR:
            raise RuntimeError("open history order is not before the anchor")
        return (ShipmentPlan(ORDER_QUANTITY, shipped, ShipmentStatus.IN_TRANSIT),), ()
    receipts: list[ReceiptPlan] = []
    shipments: list[ShipmentPlan] = []
    for offset, shape in enumerate(shapes):
        received = order_day + timedelta(days=lead + offset)
        if received > ANCHOR:
            raise RuntimeError("history receipt after anchor")
        shipped = received - timedelta(days=1)
        if shipped < order_day:
            shipped = order_day
        receipts.append(ReceiptPlan(shape.quantity, shape.rejected, received))
        shipments.append(ShipmentPlan(shape.quantity, shipped, ShipmentStatus.RECEIVED))
    return tuple(shipments), tuple(receipts)


def _accepted(quantity: int, rejected: int) -> int:
    if quantity <= 0 or rejected < 0 or rejected > quantity:
        raise RuntimeError("invalid receipt quantities")
    return quantity - rejected


def _write_order(
    session: Session,
    *,
    notes: str,
    supplier: tables.Supplier,
    product: tables.Product,
    warehouse: tables.Warehouse,
    method: tables.ShippingMethod,
    actor: tables.User,
    core: tables.User,
    unit_cost: Decimal,
    quantity: int,
    order_day: date,
    promised: date,
    status: PurchaseOrderStatus,
    received_qty: int,
    shipments: tuple[ShipmentPlan, ...],
    receipts: tuple[ReceiptPlan, ...],
    tracking_ref: str | None,
) -> None:
    created = _at(order_day, 0)
    po = tables.PurchaseOrder(
        po_number=temporary_document_number(),
        supplier=supplier,
        warehouse_id=warehouse.id,
        shipping_method=method,
        status=status,
        order_date=order_day,
        need_by_date=promised,
        notes=notes,
        submitted_at=_at(order_day, 2),
        submitted_by_user=None if status == PurchaseOrderStatus.DRAFT else core,
        created_at=created,
        updated_at=created,
    )
    assign_po_eta(po)
    session.add(po)
    line = tables.PurchaseOrderLine(
        line_no=1,
        product_id=product.id,
        quantity_ordered=quantity,
        quantity_received=received_qty,
        unit_cost=unit_cost,
        promised_date=promised,
        promised_at=_at(promised, 1),
    )
    po.lines.append(line)
    session.flush()
    po.po_number = format_po_number(po.id, created)
    session.flush()
    for index, plan in enumerate(shipments):
        shipment = _write_shipment(
            session,
            po,
            line,
            supplier,
            method,
            actor,
            plan,
            tracking_ref,
        )
        if index >= len(receipts):
            continue
        _write_receipt(
            session,
            po,
            line,
            product,
            warehouse,
            supplier,
            core,
            shipment,
            receipts[index],
        )


def _write_shipment(
    session: Session,
    po: tables.PurchaseOrder,
    line: tables.PurchaseOrderLine,
    supplier: tables.Supplier,
    method: tables.ShippingMethod,
    actor: tables.User,
    plan: ShipmentPlan,
    tracking_ref: str | None,
) -> tables.Shipment:
    created = _at(plan.shipped, 3)
    earliest, latest = shipment_eta_dates(plan.shipped, method)
    shipment = tables.Shipment(
        shipment_number=temporary_document_number(),
        purchase_order_id=po.id,
        supplier_id=supplier.id,
        shipping_method_id=method.id,
        status=plan.status,
        shipped_date=plan.shipped,
        eta_earliest_date=earliest,
        eta_latest_date=latest,
        tracking_ref=tracking_ref,
        created_by_user_id=actor.id,
        created_at=created,
        updated_at=created,
    )
    session.add(shipment)
    shipment.lines.append(
        tables.ShipmentLine(
            purchase_order_line_id=line.id,
            quantity=plan.quantity,
            created_at=created,
        )
    )
    session.flush()
    shipment.shipment_number = format_shipment_number(shipment.id, created)
    session.flush()
    return shipment


def _write_receipt(
    session: Session,
    po: tables.PurchaseOrder,
    line: tables.PurchaseOrderLine,
    product: tables.Product,
    warehouse: tables.Warehouse,
    supplier: tables.Supplier,
    core: tables.User,
    shipment: tables.Shipment,
    plan: ReceiptPlan,
) -> None:
    accepted = _accepted(plan.quantity, plan.rejected)
    received_at = _at(plan.received, 4)
    receipt = tables.GoodsReceipt(
        receipt_number=temporary_document_number(),
        purchase_order_id=po.id,
        warehouse_id=warehouse.id,
        received_at=received_at,
        delivered_date=plan.received,
        received_by=core.display_name,
        received_by_user_id=core.id,
        created_at=received_at,
        shipment_id=shipment.id,
    )
    session.add(receipt)
    receipt_line = tables.GoodsReceiptLine(
        purchase_order_line_id=line.id,
        product_id=product.id,
        quantity=plan.quantity,
        quantity_rejected=plan.rejected,
    )
    receipt.lines.append(receipt_line)
    session.flush()
    receipt.receipt_number = format_receipt_number(receipt.id, received_at)
    session.flush()
    if plan.rejected > 0:
        _write_ncr(session, receipt_line, supplier, core, plan.rejected, received_at)
    if accepted <= 0:
        return
    session.add(
        tables.InventoryMovement(
            product_id=product.id,
            warehouse_id=warehouse.id,
            movement_type=MovementType.RECEIPT,
            quantity=accepted,
            balance_after=accepted,
            goods_receipt_line_id=receipt_line.id,
            created_at=received_at,
        )
    )
    session.flush()


def _active_reason_id(session: Session) -> int:
    code = DEFAULT_REJECTION_REASONS[0].code
    reason_id = session.scalar(
        select(tables.RejectionReason.id).where(tables.RejectionReason.code == code)
    )
    if reason_id is None:
        raise RuntimeError(f"seed rejection code {code} is missing")
    return int(reason_id)


def _write_ncr(
    session: Session,
    receipt_line: tables.GoodsReceiptLine,
    supplier: tables.Supplier,
    core: tables.User,
    quantity: int,
    received_at: datetime,
) -> None:
    ncr = tables.Nonconformance(
        ncr_number=temporary_document_number(),
        goods_receipt_line_id=receipt_line.id,
        supplier_id=supplier.id,
        quantity=quantity,
        rejection_reason_id=_active_reason_id(session),
        reason="Rejected at receipt",
        status=NonconformanceStatus.OPEN,
        created_by_user_id=core.id,
        created_at=received_at,
        updated_at=received_at,
    )
    session.add(ncr)
    session.flush()
    ncr.ncr_number = format_ncr_number(ncr.id, received_at)
    session.flush()


def _recompute_balances(session: Session, warehouse_id: int) -> None:
    product_ids = session.scalars(
        select(tables.InventoryMovement.product_id)
        .where(
            tables.InventoryMovement.warehouse_id == warehouse_id,
            tables.InventoryMovement.movement_type == MovementType.RECEIPT,
        )
        .distinct()
    ).all()
    for product_id in product_ids:
        opening = session.scalar(
            select(tables.InventoryMovement).where(
                tables.InventoryMovement.product_id == product_id,
                tables.InventoryMovement.warehouse_id == warehouse_id,
                tables.InventoryMovement.movement_type == MovementType.OPENING,
            )
        )
        if opening is None:
            raise RuntimeError("missing opening movement")
        running = opening.quantity
        receipts = session.scalars(
            select(tables.InventoryMovement)
            .where(
                tables.InventoryMovement.product_id == product_id,
                tables.InventoryMovement.warehouse_id == warehouse_id,
                tables.InventoryMovement.movement_type == MovementType.RECEIPT,
            )
            .order_by(tables.InventoryMovement.created_at, tables.InventoryMovement.id)
        ).all()
        for movement in receipts:
            running += movement.quantity
            movement.balance_after = running
        balance = session.scalar(
            select(tables.InventoryBalance).where(
                tables.InventoryBalance.product_id == product_id,
                tables.InventoryBalance.warehouse_id == warehouse_id,
            )
        )
        if balance is None:
            raise RuntimeError("missing inventory balance")
        balance.quantity_on_hand = running


def _at(day: date, hour: int) -> datetime:
    return datetime(day.year, day.month, day.day, hour, tzinfo=UTC)
