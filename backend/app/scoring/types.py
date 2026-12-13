from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class SupplierRecord:
    supplier_id: int
    supplier_code: str
    supplier_name: str
    is_active: bool
    has_purchase_order: bool


@dataclass(frozen=True)
class ReceiptRecord:
    supplier_id: int
    supplier_code: str
    supplier_name: str
    product_id: int
    line_id: int
    quantity: int
    quantity_rejected: int
    receipt_date: date
    delivery_date: date
    submitted_date: date
    unit_cost: Decimal
    due_date: date


@dataclass(frozen=True)
class LineRecord:
    supplier_id: int
    supplier_code: str
    supplier_name: str
    product_id: int
    line_id: int
    ordered_quantity: int
    due_date: date
    receipts: tuple[tuple[date, int], ...]


@dataclass(frozen=True)
class ScoreRequest:
    as_of: date
    suppliers: tuple[SupplierRecord, ...]
    receipts: tuple[ReceiptRecord, ...]
    lines: tuple[LineRecord, ...]
    weights: Mapping[str, Decimal] | None = None


@dataclass(frozen=True)
class DimensionScore:
    dimension: str
    raw: Decimal | None
    score: Decimal
    weight: Decimal
    sample_size: int
    low_confidence: bool


@dataclass(frozen=True)
class SupplierScore:
    supplier_id: int
    supplier_code: str
    supplier_name: str
    as_of: date
    window_start: date
    composite: Decimal
    rank: int | None
    low_confidence: bool
    dimensions: tuple[DimensionScore, ...]
