from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.auth import hash_password
from app.config import BACKEND_DIR, get_settings
from app.models import tables
from app.models.enums import (
    MovementType,
    PurchaseOrderStatus,
    ReceivingMode,
    ShippingMode,
    UserRole,
)
from app.seed_history import seed_history
from app.services.numbering import format_po_number, temporary_document_number
from app.services.presenters import assign_po_eta


@dataclass(frozen=True)
class SupplierSpec:
    code: str
    name: str
    contact_name: str
    email: str
    phone: str
    lead_time_days: int


@dataclass(frozen=True)
class WarehouseSpec:
    code: str
    name: str
    address: str


@dataclass(frozen=True)
class ProductSpec:
    sku: str
    name: str
    description: str
    uom: str
    standard_cost: Decimal
    reorder_point: int
    supplier_code: str


@dataclass(frozen=True)
class OpeningSpec:
    sku: str
    warehouse_code: str
    quantity: int


@dataclass(frozen=True)
class ShippingMethodSpec:
    code: str
    name: str
    mode: ShippingMode
    transit_days_min: int
    transit_days_max: int
    is_default: bool


@dataclass(frozen=True)
class UserSpec:
    username: str
    display_name: str
    role: UserRole
    supplier_code: str | None
    password_env: str


@dataclass(frozen=True)
class PurchaseOrderLineSpec:
    sku: str
    quantity_ordered: int
    unit_cost: Decimal


@dataclass(frozen=True)
class PurchaseOrderSpec:
    note: str
    supplier_code: str
    warehouse_code: str
    status: PurchaseOrderStatus
    lines: tuple[PurchaseOrderLineSpec, ...]


SUPPLIERS = (
    SupplierSpec(
        "ACME",
        "Kogitore Studio",
        "Mei Chen",
        "mei.chen@acme-seals.example",
        "02-0000-0001",
        14,
    ),
    SupplierSpec(
        "HARBOR",
        "Volleydog",
        "Jonah Blake",
        "jonah.blake@harborfastener.example",
        "07-0000-0002",
        7,
    ),
    SupplierSpec(
        "LINEN",
        "kogs Linen Pack",
        "Aisha Rahman",
        "aisha.rahman@linenpack.example",
        "02-0000-0003",
        10,
    ),
    SupplierSpec(
        "NORTH",
        "Genieverse",
        "Kenji Sato",
        "kenji.sato@northwind-polymers.example",
        "04-0000-0004",
        21,
    ),
    SupplierSpec(
        "ORBIT",
        "Orbit Bearings Ltd.",
        "Lena Vogt",
        "lena.vogt@orbit-bearings.example",
        "+49-00-0000-0005",
        28,
    ),
)

WAREHOUSES = (
    WarehouseSpec(
        "WH-TPE",
        "Taipei Distribution Center",
        "No. 88 Songshou Road, Xinyi, Taipei",
    ),
    WarehouseSpec(
        "WH-KHH",
        "Kaohsiung Depot",
        "No. 12 Yugang Road, Qianzhen, Kaohsiung",
    ),
)

PRODUCTS = (
    ProductSpec(
        "SEAL-OR-025",
        "Nitrile O-Ring 25mm",
        "NBR 70 shore O-ring, 25mm inside diameter",
        "EA",
        Decimal("12.50"),
        40,
        "ACME",
    ),
    ProductSpec(
        "SEAL-OR-050",
        "Nitrile O-Ring 50mm",
        "NBR 70 shore O-ring, 50mm inside diameter",
        "EA",
        Decimal("18.00"),
        30,
        "ACME",
    ),
    ProductSpec(
        "SEAL-OR-100",
        "Nitrile O-Ring 100mm",
        "NBR 70 shore O-ring, 100mm inside diameter",
        "EA",
        Decimal("27.50"),
        20,
        "ACME",
    ),
    ProductSpec(
        "SEAL-GSK-A4",
        "Gasket Sheet 1.5mm",
        "Compressed fiber gasket sheet, sold by the kilogram",
        "KG",
        Decimal("240.00"),
        8,
        "NORTH",
    ),
    ProductSpec(
        "SEAL-GSK-A2",
        "Gasket Sheet 3mm",
        "Compressed fiber gasket sheet, 3mm thick",
        "KG",
        Decimal("410.00"),
        4,
        "NORTH",
    ),
    ProductSpec(
        "FAST-M8-25",
        "Hex Bolt M8x25",
        "Zinc-plated steel hex bolt, box of 100",
        "BOX",
        Decimal("86.00"),
        12,
        "HARBOR",
    ),
    ProductSpec(
        "FAST-M8-NUT",
        "Hex Nut M8",
        "Zinc-plated hex nut, box of 100",
        "BOX",
        Decimal("42.50"),
        12,
        "HARBOR",
    ),
    ProductSpec(
        "FAST-WASH-M8",
        "Flat Washer M8",
        "Zinc-plated flat washer, box of 200",
        "BOX",
        Decimal("28.00"),
        10,
        "HARBOR",
    ),
    ProductSpec(
        "PACK-TAPE-48",
        "Packing Tape 48mm",
        "Brown polypropylene packing tape, 48mm x 50m",
        "ROLL",
        Decimal("35.00"),
        20,
        "LINEN",
    ),
    ProductSpec(
        "PACK-BOX-M",
        "Carton Medium",
        "Double-wall carton, 400 x 300 x 250 mm",
        "EA",
        Decimal("22.00"),
        30,
        "LINEN",
    ),
    ProductSpec(
        "PACK-WRAP-50",
        "Stretch Wrap 50cm",
        "Hand stretch wrap, 50cm x 300m",
        "ROLL",
        Decimal("180.00"),
        6,
        "LINEN",
    ),
    ProductSpec(
        "BELT-V-A42",
        "V-Belt A42",
        "Classical wrapped V-belt, A section, 42 inch",
        "EA",
        Decimal("155.00"),
        5,
        "ORBIT",
    ),
    ProductSpec(
        "BRG-6204",
        "Deep Groove Bearing 6204",
        "Single-row ball bearing 6204-2RS",
        "EA",
        Decimal("95.00"),
        8,
        "ORBIT",
    ),
    ProductSpec(
        "BRG-6205",
        "Deep Groove Bearing 6205",
        "Single-row ball bearing 6205-2RS",
        "EA",
        Decimal("110.00"),
        8,
        "ORBIT",
    ),
    ProductSpec(
        "HOSE-AIR-10",
        "Air Hose 10mm",
        "Reinforced PVC air hose, sold by the metre",
        "M",
        Decimal("45.00"),
        15,
        "HARBOR",
    ),
    ProductSpec(
        "LUBE-GEAR-1",
        "Gear Oil EP 1L",
        "Industrial EP gear oil, 1 litre bottle",
        "EA",
        Decimal("260.00"),
        6,
        "NORTH",
    ),
)

OPENING = (
    OpeningSpec("SEAL-OR-025", "WH-TPE", 25),
    OpeningSpec("SEAL-OR-050", "WH-TPE", 48),
    OpeningSpec("SEAL-OR-100", "WH-TPE", 12),
    OpeningSpec("SEAL-GSK-A4", "WH-TPE", 10),
    OpeningSpec("SEAL-GSK-A2", "WH-TPE", 6),
    OpeningSpec("SEAL-GSK-A2", "WH-KHH", 2),
    OpeningSpec("FAST-M8-25", "WH-TPE", 30),
    OpeningSpec("FAST-M8-NUT", "WH-TPE", 28),
    OpeningSpec("FAST-WASH-M8", "WH-TPE", 8),
    OpeningSpec("PACK-TAPE-48", "WH-TPE", 36),
    OpeningSpec("PACK-BOX-M", "WH-TPE", 50),
    OpeningSpec("PACK-BOX-M", "WH-KHH", 12),
    OpeningSpec("PACK-WRAP-50", "WH-TPE", 9),
    OpeningSpec("BELT-V-A42", "WH-TPE", 7),
    OpeningSpec("BRG-6204", "WH-TPE", 14),
    OpeningSpec("BRG-6204", "WH-KHH", 4),
    OpeningSpec("BRG-6205", "WH-TPE", 5),
)

PURCHASE_ORDERS = (
    PurchaseOrderSpec(
        "Open replenishment for Taipei receiving",
        "ACME",
        "WH-TPE",
        PurchaseOrderStatus.SUBMITTED,
        (
            PurchaseOrderLineSpec("SEAL-OR-025", 20, Decimal("12.50")),
            PurchaseOrderLineSpec("SEAL-OR-050", 15, Decimal("18.00")),
            PurchaseOrderLineSpec("SEAL-OR-100", 8, Decimal("27.50")),
        ),
    ),
    PurchaseOrderSpec(
        "Draft fastener order, not sent",
        "HARBOR",
        "WH-TPE",
        PurchaseOrderStatus.DRAFT,
        (
            PurchaseOrderLineSpec("FAST-M8-25", 10, Decimal("86.00")),
            PurchaseOrderLineSpec("FAST-M8-NUT", 10, Decimal("42.50")),
        ),
    ),
)

SHIPPING_METHODS = (
    ShippingMethodSpec("TRUCK", "Truck", ShippingMode.TRUCK, 1, 2, True),
    ShippingMethodSpec("COURIER", "Courier", ShippingMode.COURIER, 1, 3, False),
    ShippingMethodSpec("SEA", "Sea", ShippingMode.SEA, 14, 28, False),
    ShippingMethodSpec("AIR", "Air", ShippingMode.AIR, 3, 5, False),
    ShippingMethodSpec("PICKUP", "Pickup", ShippingMode.PICKUP, 0, 0, False),
)

USERS = (
    UserSpec("core", "Buyer Planner", UserRole.CORE, None, "SEED_CORE_PASSWORD"),
    UserSpec("sat-acme", "Acme Satellite", UserRole.SATELLITE, "ACME", "SEED_SATELLITE_A_PASSWORD"),
    UserSpec(
        "sat-harbor",
        "Harbor Satellite",
        UserRole.SATELLITE,
        "HARBOR",
        "SEED_SATELLITE_B_PASSWORD",
    ),
)

_COUNT_NAMES = (
    "suppliers",
    "products",
    "warehouses",
    "opening",
    "purchase_orders",
    "users",
    "shipping_methods",
    "history",
)


class _PasswordSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    seed_core_password: str = ""
    seed_satellite_a_password: str = ""
    seed_satellite_b_password: str = ""


def _required_passwords() -> dict[str, str]:
    settings = _PasswordSettings()
    found = {
        "SEED_CORE_PASSWORD": settings.seed_core_password,
        "SEED_SATELLITE_A_PASSWORD": settings.seed_satellite_a_password,
        "SEED_SATELLITE_B_PASSWORD": settings.seed_satellite_b_password,
    }
    missing = [name for name, value in found.items() if value == ""]
    if missing:
        raise SystemExit("missing or empty: " + ", ".join(missing))
    return found


def main() -> None:
    passwords = _required_passwords()
    engine = create_engine(get_settings().database_url)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    session = factory()
    try:
        summary = load_seed(session, passwords)
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
        engine.dispose()
    print(summary)


def _ensure_receiving_settings(session: Session) -> None:
    existing = session.get(tables.ReceivingSettings, 1)
    if existing is not None:
        return
    session.add(
        tables.ReceivingSettings(
            id=1,
            default_mode=ReceivingMode.FULL,
            auto_skip_threshold=Decimal("80.0"),
            sample_percent=10,
            new_supplier_days=90,
        )
    )
    session.flush()


def load_seed(session: Session, passwords: dict[str, str]) -> str:
    _ensure_receiving_settings(session)
    counts = {name: {"created": 0, "present": 0} for name in _COUNT_NAMES}
    now = datetime.now(UTC)
    suppliers = {spec.code: _upsert_supplier(session, spec, counts, now) for spec in SUPPLIERS}
    warehouses = {spec.code: _upsert_warehouse(session, spec, counts, now) for spec in WAREHOUSES}
    products = {
        spec.sku: _upsert_product(session, spec, suppliers[spec.supplier_code], counts, now)
        for spec in PRODUCTS
    }
    for spec in OPENING:
        _seed_opening(
            session,
            products[spec.sku],
            warehouses[spec.warehouse_code],
            spec.quantity,
            counts,
            now,
        )
    shipping_methods = {
        spec.code: _upsert_shipping_method(session, spec, counts, now) for spec in SHIPPING_METHODS
    }
    _assign_default_shipping_method(session, shipping_methods["TRUCK"], now)
    for spec in USERS:
        supplier = None if spec.supplier_code is None else suppliers[spec.supplier_code]
        _upsert_user(session, spec, supplier, passwords[spec.password_env], counts, now)
    core = session.scalar(select(tables.User).where(tables.User.username == "core"))
    if core is None:
        raise RuntimeError("seed core user is missing")
    for spec in PURCHASE_ORDERS:
        _seed_purchase_order(
            session,
            spec,
            suppliers,
            warehouses,
            products,
            shipping_methods["TRUCK"],
            counts,
            now,
            core,
        )
    history_created, history_present = seed_history(session)
    counts["history"]["created"] = history_created
    counts["history"]["present"] = history_present
    return _summary(counts)


def _upsert_supplier(
    session: Session,
    spec: SupplierSpec,
    counts: dict[str, dict[str, int]],
    now: datetime,
) -> tables.Supplier:
    row = session.scalar(select(tables.Supplier).where(tables.Supplier.code == spec.code))
    values = {
        "name": spec.name,
        "contact_name": spec.contact_name,
        "email": spec.email,
        "phone": spec.phone,
        "lead_time_days": spec.lead_time_days,
    }
    if row is None:
        row = tables.Supplier(
            code=spec.code,
            is_active=True,
            created_at=now,
            updated_at=now,
            **values,
        )
        session.add(row)
        session.flush()
        _mark(counts, "suppliers", created=True)
        return row
    if _assign_changed(row, values):
        row.updated_at = now
    _mark(counts, "suppliers", created=False)
    return row


def _upsert_warehouse(
    session: Session,
    spec: WarehouseSpec,
    counts: dict[str, dict[str, int]],
    now: datetime,
) -> tables.Warehouse:
    row = session.scalar(select(tables.Warehouse).where(tables.Warehouse.code == spec.code))
    values = {"name": spec.name, "address": spec.address}
    if row is None:
        row = tables.Warehouse(code=spec.code, is_active=True, created_at=now, **values)
        session.add(row)
        session.flush()
        _mark(counts, "warehouses", created=True)
        return row
    _assign_changed(row, values)
    _mark(counts, "warehouses", created=False)
    return row


def _upsert_product(
    session: Session,
    spec: ProductSpec,
    supplier: tables.Supplier,
    counts: dict[str, dict[str, int]],
    now: datetime,
) -> tables.Product:
    row = session.scalar(select(tables.Product).where(tables.Product.sku == spec.sku))
    values = {
        "name": spec.name,
        "description": spec.description,
        "uom": spec.uom,
        "standard_cost": spec.standard_cost,
        "reorder_point": spec.reorder_point,
    }
    if row is None:
        row = tables.Product(
            sku=spec.sku,
            is_active=True,
            created_at=now,
            updated_at=now,
            default_supplier=supplier,
            **values,
        )
        session.add(row)
        session.flush()
        _mark(counts, "products", created=True)
        return row
    changed = _assign_changed(row, values)
    if row.default_supplier_id != supplier.id:
        row.default_supplier = supplier
        changed = True
    if changed:
        row.updated_at = now
    _mark(counts, "products", created=False)
    return row


def _seed_opening(
    session: Session,
    product: tables.Product,
    warehouse: tables.Warehouse,
    quantity: int,
    counts: dict[str, dict[str, int]],
    now: datetime,
) -> None:
    if _opening_present(session, product.id, warehouse.id):
        _mark(counts, "opening", created=False)
        return
    session.add(
        tables.InventoryBalance(
            product_id=product.id,
            warehouse_id=warehouse.id,
            quantity_on_hand=quantity,
            updated_at=now,
        )
    )
    session.add(
        tables.InventoryMovement(
            product_id=product.id,
            warehouse_id=warehouse.id,
            movement_type=MovementType.OPENING,
            quantity=quantity,
            balance_after=quantity,
            note="Opening stock",
            created_at=now,
        )
    )
    _mark(counts, "opening", created=True)


def _opening_present(session: Session, product_id: int, warehouse_id: int) -> bool:
    balance_id = session.scalar(
        select(tables.InventoryBalance.id).where(
            tables.InventoryBalance.product_id == product_id,
            tables.InventoryBalance.warehouse_id == warehouse_id,
        )
    )
    if balance_id is not None:
        return True
    movement_id = session.scalar(
        select(tables.InventoryMovement.id).where(
            tables.InventoryMovement.product_id == product_id,
            tables.InventoryMovement.warehouse_id == warehouse_id,
            tables.InventoryMovement.movement_type == MovementType.OPENING,
        )
    )
    return movement_id is not None


def _upsert_shipping_method(
    session: Session,
    spec: ShippingMethodSpec,
    counts: dict[str, dict[str, int]],
    now: datetime,
) -> tables.ShippingMethod:
    row = session.scalar(
        select(tables.ShippingMethod).where(tables.ShippingMethod.code == spec.code)
    )
    values = {
        "name": spec.name,
        "mode": spec.mode,
        "transit_days_min": spec.transit_days_min,
        "transit_days_max": spec.transit_days_max,
        "is_active": True,
    }
    if row is None:
        row = tables.ShippingMethod(
            code=spec.code,
            is_default=False,
            created_at=now,
            updated_at=now,
            **values,
        )
        session.add(row)
        session.flush()
        _mark(counts, "shipping_methods", created=True)
        return row
    changed = _assign_changed(row, values)
    if row.is_default and not spec.is_default:
        row.is_default = False
        changed = True
    if changed:
        row.updated_at = now
    _mark(counts, "shipping_methods", created=False)
    return row


def _assign_default_shipping_method(
    session: Session,
    truck: tables.ShippingMethod,
    now: datetime,
) -> None:
    session.flush()
    if truck.is_default:
        return
    current = session.scalars(
        select(tables.ShippingMethod).where(tables.ShippingMethod.is_default.is_(True))
    ).all()
    for row in current:
        row.is_default = False
        row.updated_at = now
    session.flush()
    truck.is_default = True
    truck.updated_at = now
    session.flush()


def _upsert_user(
    session: Session,
    spec: UserSpec,
    supplier: tables.Supplier | None,
    password: str,
    counts: dict[str, dict[str, int]],
    now: datetime,
) -> None:
    supplier_id = None if supplier is None else supplier.id
    password_hash = hash_password(password)
    row = session.scalar(select(tables.User).where(tables.User.username == spec.username))
    if row is None:
        session.add(
            tables.User(
                username=spec.username,
                display_name=spec.display_name,
                password_hash=password_hash,
                role=spec.role,
                supplier_id=supplier_id,
                is_active=True,
                created_at=now,
                updated_at=now,
            )
        )
        session.flush()
        _mark(counts, "users", created=True)
        return
    row.display_name = spec.display_name
    row.password_hash = password_hash
    row.role = spec.role
    row.supplier_id = supplier_id
    row.is_active = True
    row.updated_at = now
    _mark(counts, "users", created=False)


def _seed_purchase_order(
    session: Session,
    spec: PurchaseOrderSpec,
    suppliers: dict[str, tables.Supplier],
    warehouses: dict[str, tables.Warehouse],
    products: dict[str, tables.Product],
    truck: tables.ShippingMethod,
    counts: dict[str, dict[str, int]],
    now: datetime,
    core: tables.User,
) -> None:
    existing = session.scalar(
        select(tables.PurchaseOrder).where(tables.PurchaseOrder.notes == spec.note)
    )
    if existing is not None:
        if existing.shipping_method_id != truck.id:
            existing.shipping_method = truck
            existing.updated_at = now
        _mark(counts, "purchase_orders", created=False)
        return
    supplier = suppliers[spec.supplier_code]
    po = tables.PurchaseOrder(
        po_number=temporary_document_number(),
        supplier=supplier,
        warehouse=warehouses[spec.warehouse_code],
        shipping_method=truck,
        status=spec.status,
        order_date=now.date(),
        need_by_date=now.date() + timedelta(days=supplier.lead_time_days),
        notes=spec.note,
        submitted_at=now if spec.status == PurchaseOrderStatus.SUBMITTED else None,
        submitted_by_user=None if spec.status == PurchaseOrderStatus.DRAFT else core,
        created_at=now,
        updated_at=now,
    )
    if spec.status != PurchaseOrderStatus.DRAFT:
        assign_po_eta(po)
    session.add(po)
    for index, line in enumerate(spec.lines, start=1):
        po.lines.append(
            tables.PurchaseOrderLine(
                line_no=index,
                product=products[line.sku],
                quantity_ordered=line.quantity_ordered,
                quantity_received=0,
                unit_cost=line.unit_cost,
            )
        )
    session.flush()
    po.po_number = format_po_number(po.id, now)
    _mark(counts, "purchase_orders", created=True)


def _assign_changed(row: object, values: dict[str, object]) -> bool:
    changed = False
    for key, value in values.items():
        if getattr(row, key) != value:
            setattr(row, key, value)
            changed = True
    return changed


def _mark(counts: dict[str, dict[str, int]], name: str, *, created: bool) -> None:
    counts[name]["created" if created else "present"] += 1


def _summary(counts: dict[str, dict[str, int]]) -> str:
    parts = [
        f"{name} created={counts[name]['created']} present={counts[name]['present']}"
        for name in _COUNT_NAMES
    ]
    return "seed: " + "; ".join(parts)


if __name__ == "__main__":
    main()
