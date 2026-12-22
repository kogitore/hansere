import math
import re
from collections.abc import Callable
from datetime import UTC, date, datetime
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum
from typing import Annotated, Any, Literal, Self
from uuid import UUID

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    PlainSerializer,
    WithJsonSchema,
    model_serializer,
    model_validator,
)

from app.models.enums import (
    ChangeField,
    ChangeRequestStatus,
    CorrectionKind,
    EtaSource,
    InspectionMode,
    LeadTimeSource,
    MovementType,
    NonconformanceStatus,
    PurchaseOrderStatus,
    ReceivingMode,
    ScheduleStatus,
    ScoringDimension,
    ShipmentStatus,
    ShippingMode,
    UserRole,
)

_MONEY_PATTERN = re.compile(r"^-?\d+(\.\d{1,2})?$")
_MONEY_JSON_SCHEMA = {"type": "string", "pattern": r"^-?\d+(\.\d{1,2})?$"}


def parse_money(value: object) -> Decimal:
    if isinstance(value, Decimal):
        return value
    if isinstance(value, str) and _MONEY_PATTERN.fullmatch(value):
        return Decimal(value)
    raise ValueError("money must be a decimal string")


def serialize_money(value: Decimal) -> str:
    quantized = value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"{quantized:.2f}"


def serialize_timestamp(value: datetime) -> str:
    aware = value if value.tzinfo is not None else value.replace(tzinfo=UTC)
    return aware.astimezone(UTC).isoformat(timespec="microseconds")


_TIMESTAMP_JSON_SCHEMA = {"type": "string", "format": "date-time"}

Timestamp = Annotated[
    datetime,
    PlainSerializer(serialize_timestamp, return_type=str, when_used="json"),
    WithJsonSchema(_TIMESTAMP_JSON_SCHEMA, mode="validation"),
    WithJsonSchema(_TIMESTAMP_JSON_SCHEMA, mode="serialization"),
]

Money = Annotated[
    Decimal,
    BeforeValidator(parse_money),
    PlainSerializer(serialize_money, return_type=str, when_used="json"),
    WithJsonSchema(_MONEY_JSON_SCHEMA, mode="validation"),
    WithJsonSchema(_MONEY_JSON_SCHEMA, mode="serialization"),
]


def non_negative_money(value: Decimal) -> Decimal:
    if value < 0:
        raise ValueError("must be greater than or equal to 0")
    return value


def omit_schema_default(schema: dict[str, object]) -> None:
    schema.pop("default", None)


NonNegativeMoney = Annotated[Money, AfterValidator(non_negative_money)]

_SCORE_POINT_PATTERN = re.compile(r"^-?\d+\.\d$")
_SCORE_POINT_JSON_SCHEMA = {"type": "string", "pattern": r"^-?\d+\.\d$"}
_WEIGHT_VALUE_PATTERN = re.compile(r"^-?\d+(\.\d+)?$")
_WEIGHT_VALUE_JSON_SCHEMA = {"type": "string", "pattern": r"^-?\d+(\.\d+)?$"}
_RAW_VALUE_PATTERN = re.compile(r"^-?\d+\.\d{4}$")
_RAW_VALUE_JSON_SCHEMA = {"type": "string", "pattern": r"^-?\d+\.\d{4}$"}


def parse_score_point(value: object) -> Decimal:
    if isinstance(value, Decimal):
        return value
    if isinstance(value, str) and _SCORE_POINT_PATTERN.fullmatch(value):
        return Decimal(value)
    raise ValueError("score must be a one-decimal string")


def serialize_score_point(value: Decimal) -> str:
    quantized = value.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    return f"{quantized:.1f}"


def parse_weight_value(value: object) -> Decimal:
    if isinstance(value, Decimal):
        return value
    if isinstance(value, str) and _WEIGHT_VALUE_PATTERN.fullmatch(value):
        return Decimal(value)
    raise ValueError("weight must be a decimal string")


def parse_weight_input(value: object) -> Decimal:
    if isinstance(value, Decimal):
        return value
    if isinstance(value, bool):
        raise ValueError("weight must be a decimal string or number")
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("weight must be a decimal string or number")
        return Decimal(str(value))
    if isinstance(value, str) and _WEIGHT_VALUE_PATTERN.fullmatch(value):
        return Decimal(value)
    raise ValueError("weight must be a decimal string or number")


def serialize_weight_value(value: Decimal) -> str:
    quantized = value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"{quantized:.2f}"


def parse_raw_value(value: object) -> Decimal:
    if isinstance(value, Decimal):
        return value
    if isinstance(value, str) and _RAW_VALUE_PATTERN.fullmatch(value):
        return Decimal(value)
    raise ValueError("raw value must be a four-decimal string")


def serialize_raw_value(value: Decimal) -> str:
    quantized = value.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
    return f"{quantized:.4f}"


ScorePoint = Annotated[
    Decimal,
    BeforeValidator(parse_score_point),
    PlainSerializer(serialize_score_point, return_type=str, when_used="json"),
    WithJsonSchema(_SCORE_POINT_JSON_SCHEMA, mode="validation"),
    WithJsonSchema(_SCORE_POINT_JSON_SCHEMA, mode="serialization"),
]

WeightValue = Annotated[
    Decimal,
    BeforeValidator(parse_weight_value),
    PlainSerializer(serialize_weight_value, return_type=str, when_used="json"),
    WithJsonSchema(_WEIGHT_VALUE_JSON_SCHEMA, mode="validation"),
    WithJsonSchema(_WEIGHT_VALUE_JSON_SCHEMA, mode="serialization"),
]

_WEIGHT_INPUT_JSON_SCHEMA = {
    "anyOf": [
        {"type": "string", "pattern": r"^-?\d+(\.\d+)?$"},
        {"type": "number"},
    ]
}

WeightInputValue = Annotated[
    Decimal,
    BeforeValidator(parse_weight_input),
    WithJsonSchema(_WEIGHT_INPUT_JSON_SCHEMA, mode="validation"),
]

RawValue = Annotated[
    Decimal,
    BeforeValidator(parse_raw_value),
    PlainSerializer(serialize_raw_value, return_type=str, when_used="json"),
    WithJsonSchema(_RAW_VALUE_JSON_SCHEMA, mode="validation"),
    WithJsonSchema(_RAW_VALUE_JSON_SCHEMA, mode="serialization"),
]


class PromiseStatus(StrEnum):
    UNCONFIRMED = "unconfirmed"
    PARTIAL = "partial"
    CONFIRMED = "confirmed"


class CertificateStatus(StrEnum):
    EXPIRED = "expired"
    EXPIRING = "expiring"
    VALID = "valid"


class APIModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Page[ItemT](APIModel):
    items: list[ItemT]
    total: int
    limit: int
    offset: int


class ErrorResponse(APIModel):
    code: str
    message: str


class ApiTokenValidationIssue(APIModel):
    loc: list[str | int]
    msg: str
    type: str
    input: Any | None = None
    ctx: dict[str, Any] | None = None
    url: str | None = None


class ApiTokenValidationError(APIModel):
    detail: list[ApiTokenValidationIssue]


ApiTokenUnprocessable = ErrorResponse | ApiTokenValidationError


class HealthResponse(APIModel):
    status: Literal["ok"]
    database: Literal["ok", "unavailable"]


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=200)


class CurrentUser(APIModel):
    id: int
    username: str
    display_name: str
    role: UserRole
    supplier_id: int | None
    supplier_name: str | None
    is_guest: bool


class DemoAccount(StrEnum):
    CORE = "core"
    SAT_ACME = "sat-acme"
    SAT_HARBOR = "sat-harbor"


class DemoLoginRequest(BaseModel):
    account: DemoAccount


class DemoAccountOption(APIModel):
    account: DemoAccount
    role: UserRole
    display_name: str
    supplier_name: str | None


class AuthOptions(APIModel):
    demo_accounts: list[DemoAccountOption]


def _label_without_nul(value: str) -> str:
    if "\x00" in value:
        raise ValueError("label must not contain a NUL character")
    return value


class ApiTokenCreate(BaseModel):
    label: Annotated[str, Field(min_length=1, max_length=200), AfterValidator(_label_without_nul)]
    expires_at: datetime
    can_write: bool = False


class ApiToken(APIModel):
    id: int
    prefix: str
    label: str
    can_read: bool
    can_write: bool
    expires_at: Timestamp
    revoked_at: Timestamp | None


class ApiTokenCreated(APIModel):
    id: int
    token: str
    prefix: str
    label: str
    can_read: bool
    can_write: bool
    expires_at: Timestamp
    revoked_at: Timestamp | None


class ShippingMethodCreate(BaseModel):
    code: str = Field(min_length=1, max_length=32)
    name: str = Field(min_length=1, max_length=100)
    mode: ShippingMode
    transit_days_min: int = Field(ge=0)
    transit_days_max: int = Field(ge=0)
    is_default: bool = False

    @model_validator(mode="after")
    def reject_inverted_transit_days(self) -> Self:
        if self.transit_days_min > self.transit_days_max:
            raise ValueError("transit_days_min must be less than or equal to transit_days_max")
        return self


class ShippingMethodUpdate(BaseModel):
    code: str | None = Field(default=None, min_length=1, max_length=32)
    name: str | None = Field(default=None, min_length=1, max_length=100)
    mode: ShippingMode | None = None
    transit_days_min: int | None = Field(default=None, ge=0)
    transit_days_max: int | None = Field(default=None, ge=0)
    is_default: bool | None = None
    is_active: bool | None = None


class ShippingMethod(APIModel):
    id: int
    code: str
    name: str
    mode: ShippingMode
    transit_days_min: int
    transit_days_max: int
    is_default: bool
    is_active: bool
    created_at: Timestamp
    updated_at: Timestamp


class SupplierCreate(BaseModel):
    code: str = Field(min_length=1, max_length=32)
    name: str = Field(min_length=1, max_length=200)
    contact_name: str | None = None
    email: str | None = None
    phone: str | None = None
    lead_time_days: int = Field(default=7, ge=0)


class SupplierUpdate(BaseModel):
    code: str | None = Field(default=None, min_length=1, max_length=32)
    name: str | None = Field(default=None, min_length=1, max_length=200)
    contact_name: str | None = None
    email: str | None = None
    phone: str | None = None
    lead_time_days: int | None = Field(default=None, ge=0)
    is_active: bool | None = None


class Supplier(APIModel):
    id: int
    code: str
    name: str
    contact_name: str | None
    email: str | None
    phone: str | None
    lead_time_days: int
    is_active: bool
    created_at: Timestamp
    updated_at: Timestamp


class ProductCreate(BaseModel):
    sku: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None
    uom: str = Field(default="EA", min_length=1, max_length=16)
    standard_cost: NonNegativeMoney = Decimal("0.00")
    reorder_point: int = Field(default=0, ge=0)
    default_supplier_id: int | None = None


class ProductUpdate(BaseModel):
    sku: str | None = Field(default=None, min_length=1, max_length=64)
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    uom: str | None = Field(default=None, min_length=1, max_length=16)
    standard_cost: NonNegativeMoney | None = None
    reorder_point: int | None = Field(default=None, ge=0)
    default_supplier_id: int | None = None
    is_active: bool | None = None


class Product(APIModel):
    id: int
    sku: str
    name: str
    description: str | None
    uom: str
    standard_cost: Money
    reorder_point: int
    default_supplier_id: int | None
    default_supplier_name: str | None
    is_active: bool
    created_at: Timestamp
    updated_at: Timestamp


class Warehouse(APIModel):
    id: int
    code: str
    name: str
    address: str | None
    is_active: bool
    created_at: Timestamp


class ApprovedSupplierCreate(BaseModel):
    product_id: int
    supplier_id: int
    unit_price: NonNegativeMoney
    lead_time_days: int = Field(ge=0)
    min_order_qty: int = Field(ge=1)
    shipping_method_id: int | None = None


class ApprovedSupplierUpdate(BaseModel):
    unit_price: NonNegativeMoney | None = None
    lead_time_days: int | None = Field(default=None, ge=0)
    min_order_qty: int | None = Field(default=None, ge=1)
    shipping_method_id: int | None = None
    is_active: bool | None = None


class ApprovedSupplier(APIModel):
    id: int
    product_id: int
    product_sku: str
    product_name: str
    supplier_id: int
    supplier_name: str
    unit_price: Money
    lead_time_days: int
    min_order_qty: int
    shipping_method_id: int | None
    shipping_method_name: str | None
    is_active: bool
    created_at: Timestamp
    updated_at: Timestamp


class LeadTimeUpsert(BaseModel):
    supplier_id: int
    product_id: int
    shipping_method_id: int | None = None
    lead_time_days: int = Field(ge=0)


class LeadTime(APIModel):
    id: int
    supplier_id: int
    supplier_name: str
    product_id: int
    product_sku: str
    product_name: str
    shipping_method_id: int | None
    shipping_method_name: str | None
    lead_time_days: int
    created_at: Timestamp
    updated_at: Timestamp


class PromiseLine(BaseModel):
    purchase_order_line_id: int
    promised_date: date


class PromiseConfirmation(BaseModel):
    lines: list[PromiseLine] = Field(min_length=1)

    @model_validator(mode="after")
    def reject_duplicate_purchase_order_line_ids(self) -> Self:
        line_ids = [line.purchase_order_line_id for line in self.lines]
        if len(line_ids) != len(set(line_ids)):
            raise ValueError("duplicate purchase_order_line_id")
        return self


class ShipmentLineInput(BaseModel):
    purchase_order_line_id: int
    quantity: int = Field(gt=0)


class ShipmentCreate(BaseModel):
    shipping_method_id: int
    shipped_date: date
    tracking_ref: str | None = Field(default=None, max_length=100)
    notes: str | None = None
    lines: list[ShipmentLineInput] = Field(min_length=1)

    @model_validator(mode="after")
    def reject_duplicate_purchase_order_line_ids(self) -> Self:
        line_ids = [line.purchase_order_line_id for line in self.lines]
        if len(line_ids) != len(set(line_ids)):
            raise ValueError("duplicate purchase_order_line_id")
        return self


class ShipmentLine(APIModel):
    id: int
    purchase_order_line_id: int
    product_id: int
    product_sku: str
    product_name: str
    quantity: int


class ShipmentSummary(APIModel):
    id: int
    shipment_number: str
    purchase_order_id: int
    po_number: str
    supplier_id: int
    supplier_name: str
    shipping_method_id: int
    shipping_method_name: str
    status: ShipmentStatus
    shipped_date: date
    eta_earliest_date: date
    eta_latest_date: date
    tracking_ref: str | None
    created_at: Timestamp


class Shipment(ShipmentSummary):
    notes: str | None
    updated_at: Timestamp
    lines: list[ShipmentLine]


class PurchaseOrderLineInput(BaseModel):
    product_id: int
    quantity_ordered: int = Field(gt=0)
    unit_cost: NonNegativeMoney


class PurchaseOrderCreate(BaseModel):
    supplier_id: int
    warehouse_id: int
    shipping_method_id: int | None = None
    need_by_date: date | None = None
    notes: str | None = None
    lines: list[PurchaseOrderLineInput] = Field(min_length=1)

    @model_validator(mode="after")
    def reject_duplicate_product_ids(self) -> Self:
        product_ids = [line.product_id for line in self.lines]
        if len(product_ids) != len(set(product_ids)):
            raise ValueError("duplicate product_id")
        return self


class PurchaseOrderLine(APIModel):
    id: int
    line_no: int
    product_id: int
    product_sku: str
    product_name: str
    uom: str
    quantity_ordered: int
    quantity_received: int
    quantity_remaining: int
    quantity_in_transit: int
    unit_cost: Money
    line_total: Money
    promised_date: date | None
    eta_earliest_date: date | None
    eta_latest_date: date | None
    eta_source: EtaSource


class ReceivingModeSource(StrEnum):
    SUPPLIER = "supplier"
    COMPANY = "company"


class ReceivingModeReason(StrEnum):
    NEW_SUPPLIER = "new_supplier"
    INSUFFICIENT_DATA = "insufficient_data"
    SCORE_AT_OR_ABOVE = "score_at_or_above"
    SCORE_BELOW = "score_below"


class ReceivingSettings(APIModel):
    default_mode: ReceivingMode
    auto_skip_threshold: ScorePoint
    sample_percent: int
    new_supplier_days: int
    updated_at: Timestamp


class ReceivingSettingsUpdate(BaseModel):
    default_mode: ReceivingMode
    auto_skip_threshold: ScorePoint = Field(ge=0, le=100)
    sample_percent: int = Field(ge=1, le=100)
    new_supplier_days: int = Field(ge=0, le=3650)


class ResolvedReceivingMode(APIModel):
    mode: InspectionMode
    configured_mode: ReceivingMode
    source: ReceivingModeSource
    reason: ReceivingModeReason | None
    stability_score: ScorePoint | None
    stability_sample_size: int
    threshold: ScorePoint
    sample_percent: int


class SupplierReceivingMode(APIModel):
    supplier_id: int
    supplier_code: str
    supplier_name: str
    override_mode: ReceivingMode | None
    resolved: ResolvedReceivingMode


class SupplierReceivingModeUpdate(BaseModel):
    mode: ReceivingMode | None


class GoodsReceiptLineInput(BaseModel):
    purchase_order_line_id: int
    quantity: int = Field(gt=0)
    quantity_rejected: int = Field(default=0, ge=0, json_schema_extra=omit_schema_default)
    rejection_reason_id: int | None = None
    rejection_note: str | None = None
    sample_quantity: int | None = None
    sample_defects: int | None = None

    @model_validator(mode="after")
    def reject_rejected_above_quantity(self) -> Self:
        if self.quantity_rejected > self.quantity:
            raise ValueError("quantity_rejected must be less than or equal to quantity")
        if self.quantity_rejected > 0:
            if self.rejection_reason_id is None:
                raise ValueError(
                    "rejection_reason_id is required when quantity_rejected is above 0"
                )
        elif self.rejection_reason_id is not None or self.rejection_note is not None:
            raise ValueError("rejection fields are only allowed when quantity_rejected is above 0")
        return self


class GoodsReceiptCreate(BaseModel):
    delivered_date: date | None = None
    notes: str | None = None
    shipment_id: int | None = None
    inspection_mode: InspectionMode = Field(
        default=InspectionMode.FULL,
        json_schema_extra=omit_schema_default,
    )
    lines: list[GoodsReceiptLineInput] = Field(min_length=1)

    @model_validator(mode="after")
    def reject_duplicate_purchase_order_line_ids(self) -> Self:
        line_ids = [line.purchase_order_line_id for line in self.lines]
        if len(line_ids) != len(set(line_ids)):
            raise ValueError("duplicate purchase_order_line_id")
        return self

    @model_validator(mode="after")
    def reject_sample_fields_for_mode(self) -> Self:
        sampling = self.inspection_mode == InspectionMode.SAMPLING
        for line in self.lines:
            if sampling:
                if line.sample_quantity is None or line.sample_defects is None:
                    raise ValueError("sample_quantity and sample_defects are required for sampling")
                if line.sample_quantity < 1 or line.sample_quantity > line.quantity:
                    raise ValueError("sample_quantity must be between 1 and quantity")
                if line.sample_defects < 0 or line.sample_defects > line.sample_quantity:
                    raise ValueError("sample_defects must be between 0 and sample_quantity")
                if line.sample_defects > 0 and line.quantity_rejected < line.sample_defects:
                    raise ValueError("quantity_rejected must be at least sample_defects")
            elif line.sample_quantity is not None or line.sample_defects is not None:
                raise ValueError("sample fields are only allowed for sampling")
        return self


class GoodsReceiptCorrectionLineInput(BaseModel):
    goods_receipt_line_id: int
    kind: CorrectionKind
    quantity: int = Field(gt=0)
    rejection_reason_id: int | None = None
    reason: str | None = None

    @model_validator(mode="after")
    def reject_reason_for_kind(self) -> Self:
        if self.kind == CorrectionKind.REJECTION and self.rejection_reason_id is None:
            raise ValueError("rejection_reason_id is required for a rejection")
        if self.kind == CorrectionKind.SHORTAGE and self.rejection_reason_id is not None:
            raise ValueError("rejection_reason_id is not allowed for a shortage")
        return self


class GoodsReceiptCorrectionCreate(BaseModel):
    lines: list[GoodsReceiptCorrectionLineInput] = Field(min_length=1)

    @model_validator(mode="after")
    def reject_duplicate_goods_receipt_line_ids(self) -> Self:
        line_ids = [line.goods_receipt_line_id for line in self.lines]
        if len(line_ids) != len(set(line_ids)):
            raise ValueError("duplicate goods_receipt_line_id")
        return self


class GoodsReceiptCorrection(APIModel):
    id: int
    goods_receipt_line_id: int
    kind: CorrectionKind
    quantity: int
    reason: str | None
    created_by_display_name: str
    created_at: Timestamp


class GoodsReceiptLine(APIModel):
    id: int
    purchase_order_line_id: int
    product_id: int
    product_sku: str
    product_name: str
    quantity: int
    quantity_rejected: int
    quantity_accepted: int
    sample_quantity: int | None
    sample_defects: int | None

    @model_serializer(mode="wrap")
    def drop_unset_sample(self, handler: Callable[..., object]) -> object:
        data = handler(self)
        if not isinstance(data, dict):
            return data
        if data.get("sample_quantity") is None and data.get("sample_defects") is None:
            data.pop("sample_quantity", None)
            data.pop("sample_defects", None)
        return data


class GoodsReceiptSummary(APIModel):
    id: int
    receipt_number: str
    purchase_order_id: int
    po_number: str
    warehouse_id: int
    received_at: Timestamp
    delivered_date: date
    received_by: str
    total_quantity: int
    inspection_mode: InspectionMode


class GoodsReceipt(GoodsReceiptSummary):
    notes: str | None
    shipment_id: int | None
    lines: list[GoodsReceiptLine]
    corrections: list[GoodsReceiptCorrection]


class PurchaseOrderSummary(APIModel):
    id: int
    po_number: str
    status: PurchaseOrderStatus
    promise_status: PromiseStatus
    supplier_id: int
    supplier_name: str
    warehouse_id: int
    warehouse_code: str
    order_date: date
    need_by_date: date | None
    shipping_method_id: int | None
    shipping_method_name: str | None
    eta_earliest_date: date | None
    eta_latest_date: date | None
    suggested_ship_date: date | None
    suggested_delivery_date: date | None
    schedule_status: ScheduleStatus
    schedule_days_late: int | None
    total_quantity_ordered: int
    total_quantity_received: int
    total_amount: Money
    created_at: Timestamp


class PurchaseOrder(PurchaseOrderSummary):
    notes: str | None
    submitted_at: Timestamp | None
    submitted_by: str | None
    cancelled_at: Timestamp | None
    updated_at: Timestamp
    lead_time_days: int
    lead_time_source: LeadTimeSource
    current_eta_earliest_date: date | None
    current_eta_latest_date: date | None
    current_eta_source: EtaSource
    lines: list[PurchaseOrderLine]
    receipts: list[GoodsReceiptSummary]
    shipments: list[ShipmentSummary]


class ProductPurchaseOrderLine(APIModel):
    purchase_order_id: int
    po_number: str
    status: PurchaseOrderStatus
    supplier_id: int
    supplier_name: str
    warehouse_id: int
    warehouse_code: str
    order_date: date
    need_by_date: date | None
    line_id: int
    line_no: int
    quantity_ordered: int
    quantity_received: int
    quantity_remaining: int
    quantity_in_transit: int
    unit_cost: Money
    promised_date: date | None
    eta_earliest_date: date | None
    eta_latest_date: date | None


class InventoryItem(APIModel):
    product_id: int
    sku: str
    product_name: str
    uom: str
    warehouse_id: int
    warehouse_code: str
    quantity_on_hand: int
    quantity_on_order: int
    reorder_point: int
    below_reorder: bool


class InventoryMovement(APIModel):
    id: int
    product_id: int
    sku: str
    product_name: str
    warehouse_id: int
    warehouse_code: str
    movement_type: MovementType
    quantity: int
    balance_after: int
    goods_receipt_id: int | None
    receipt_number: str | None
    purchase_order_id: int | None
    po_number: str | None
    note: str | None
    created_at: Timestamp


class ChangeRequestCreate(BaseModel):
    purchase_order_line_id: int
    field: ChangeField
    new_value: str = Field(min_length=1, max_length=200)
    reason: str = Field(min_length=1)


class ChangeDecision(BaseModel):
    note: str | None = None


class ChangeRequest(APIModel):
    id: int
    purchase_order_id: int
    po_number: str
    supplier_id: int
    supplier_name: str
    purchase_order_line_id: int
    product_id: int
    product_sku: str
    field: ChangeField
    old_value: str
    new_value: str
    reason: str
    proposed_by_role: UserRole
    proposed_by_user_id: int
    status: ChangeRequestStatus
    decided_by_user_id: int | None
    decided_at: Timestamp | None
    decision_note: str | None
    created_at: Timestamp
    updated_at: Timestamp


_REJECTION_CODE = re.compile(r"^[A-Z0-9-]{1,16}$")


def _rejection_code(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("invalid rejection code")
    code = value.strip().upper()
    if _REJECTION_CODE.fullmatch(code) is None:
        raise ValueError("invalid rejection code")
    return code


def _trimmed_name(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("invalid name")
    name = value.strip()
    if not name or len(name) > 100:
        raise ValueError("invalid name")
    return name


RejectionCode = Annotated[str, BeforeValidator(_rejection_code)]
RejectionName = Annotated[str, BeforeValidator(_trimmed_name)]


class RejectionReasonRef(APIModel):
    code: str
    name: str


class RejectionReason(APIModel):
    id: int
    code: str
    name: str
    requires_note: bool
    is_active: bool
    sort_order: int


class RejectionReasonCreate(BaseModel):
    code: RejectionCode
    name: RejectionName
    requires_note: bool = False
    sort_order: int = 0


class RejectionReasonUpdate(BaseModel):
    name: RejectionName | None = None
    requires_note: bool | None = None
    is_active: bool | None = None
    sort_order: int | None = None


class NonconformanceCreate(BaseModel):
    goods_receipt_line_id: int
    quantity: int = Field(gt=0)
    rejection_reason_id: int
    note: str | None = None


class NonconformanceResponse(BaseModel):
    response: str = Field(min_length=1)


class Nonconformance(APIModel):
    id: int
    ncr_number: str
    goods_receipt_line_id: int
    goods_receipt_id: int
    receipt_number: str
    purchase_order_id: int
    po_number: str
    supplier_id: int
    supplier_name: str
    product_id: int
    product_sku: str
    quantity: int
    rejection_reason: RejectionReasonRef | None
    reason: str | None
    status: NonconformanceStatus
    supplier_response: str | None
    responded_at: Timestamp | None
    closed_at: Timestamp | None
    created_at: Timestamp


class SupplierCertificateCreate(BaseModel):
    supplier_id: int
    cert_type: str = Field(min_length=1, max_length=64)
    identifier: str = Field(min_length=1, max_length=100)
    issued_on: date | None = None
    expires_on: date

    @model_validator(mode="after")
    def reject_issued_after_expiry(self) -> Self:
        if self.issued_on is not None and self.issued_on > self.expires_on:
            raise ValueError("issued_on must be less than or equal to expires_on")
        return self


class SupplierCertificateUpdate(BaseModel):
    cert_type: str | None = Field(default=None, min_length=1, max_length=64)
    identifier: str | None = Field(default=None, min_length=1, max_length=100)
    issued_on: date | None = None
    expires_on: date | None = None


class SupplierCertificate(APIModel):
    id: int
    supplier_id: int
    supplier_name: str
    cert_type: str
    identifier: str
    issued_on: date | None
    expires_on: date
    status: CertificateStatus
    created_at: Timestamp
    updated_at: Timestamp


class ScorecardDimension(APIModel):
    dimension: ScoringDimension
    raw: RawValue | None
    score: ScorePoint
    weight: WeightValue
    sample_size: int = Field(ge=0)
    low_confidence: bool


class Scorecard(APIModel):
    supplier_id: int
    supplier_code: str
    supplier_name: str
    as_of: date
    window_start: date
    composite: ScorePoint
    rank: int | None
    low_confidence: bool
    dimensions: list[ScorecardDimension]


class ScoringWeights(APIModel):
    quality: WeightValue
    price: WeightValue
    on_time: WeightValue
    fill_rate: WeightValue
    lead_time: WeightValue
    lead_time_stability: WeightValue
    updated_at: Timestamp


class ScoringWeightsUpdate(BaseModel):
    quality: WeightInputValue
    price: WeightInputValue
    on_time: WeightInputValue
    fill_rate: WeightInputValue
    lead_time: WeightInputValue
    lead_time_stability: WeightInputValue


class ScoringWeightAuditEntry(APIModel):
    id: int
    change_set_id: UUID
    dimension: ScoringDimension
    old_weight: WeightValue
    new_weight: WeightValue
    changed_by_user_id: int
    changed_by_display_name: str
    changed_at: Timestamp


class SpendGroupBy(StrEnum):
    SUPPLIER = "supplier"
    PRODUCT = "product"


class ComparisonBest(APIModel):
    unit_price: list[int]
    landed_unit_price: list[int]
    fastest_transit_days: list[int]
    quoted_lead_time_days: list[int]
    fastest_delivery_days: list[int]
    earliest_delivery_date: list[int]
    stability_score: list[int]
    composite: list[int]


class SupplierComparisonRow(APIModel):
    supplier_id: int
    supplier_code: str
    supplier_name: str
    shipping_method_id: int | None
    shipping_method_name: str | None
    unit_price: Money
    landed_unit_price: Money
    fastest_transit_days: int | None
    quoted_lead_time_days: int
    fastest_delivery_days: int | None
    earliest_delivery_date: date | None
    stability_score: ScorePoint
    composite: ScorePoint
    min_order_qty: int
    history_sample_size: int


class SupplierComparison(APIModel):
    product_id: int
    product_sku: str
    product_name: str
    as_of: date
    rows: list[SupplierComparisonRow]
    best: ComparisonBest


class OnTimeTrendPoint(APIModel):
    year: int
    month: int
    events: int
    on_time_events: int
    rate: RawValue | None


class OnTimeTrendSeries(APIModel):
    supplier_id: int
    supplier_code: str
    supplier_name: str
    points: list[OnTimeTrendPoint]


class OnTimeTrend(APIModel):
    as_of: date
    months: int
    event_count: int
    series: list[OnTimeTrendSeries]


class LeadTimeBuckets(APIModel):
    days_0_3: int
    days_4_7: int
    days_8_14: int
    days_15_21: int
    days_22_30: int
    days_31_plus: int


class LeadTimeDistributionRow(APIModel):
    supplier_id: int
    supplier_code: str
    supplier_name: str
    sample_size: int
    minimum: ScorePoint
    p25: ScorePoint
    median: ScorePoint
    p75: ScorePoint
    maximum: ScorePoint
    buckets: LeadTimeBuckets


class LeadTimeDistribution(APIModel):
    as_of: date
    window_start: date
    event_count: int
    rows: list[LeadTimeDistributionRow]


class OpenPoAgingOrder(APIModel):
    purchase_order_id: int
    po_number: str
    supplier_id: int
    supplier_code: str
    supplier_name: str
    submitted_on: date
    age_days: int
    due_date: date | None
    days_late: int | None


class OpenPoAgingBuckets(APIModel):
    days_0_7: int
    days_8_30: int
    days_31_60: int
    days_60_plus: int


class OpenPoAging(APIModel):
    as_of: date
    orders: list[OpenPoAgingOrder]
    buckets: OpenPoAgingBuckets
    late: list[OpenPoAgingOrder]


class SpendRow(APIModel):
    group_id: int
    group_code: str
    group_name: str
    accepted_spend: Money
    open_committed: Money


class SpendReport(APIModel):
    as_of: date
    window_start: date
    group_by: SpendGroupBy
    rows: list[SpendRow]
    accepted_spend_total: Money
    open_committed_total: Money


__all__ = [
    "ApiToken",
    "ApiTokenCreate",
    "ApiTokenCreated",
    "ApprovedSupplier",
    "ApprovedSupplierCreate",
    "ApprovedSupplierUpdate",
    "CertificateStatus",
    "ChangeDecision",
    "ChangeField",
    "ChangeRequest",
    "ChangeRequestCreate",
    "ChangeRequestStatus",
    "ComparisonBest",
    "CurrentUser",
    "ErrorResponse",
    "CorrectionKind",
    "GoodsReceipt",
    "GoodsReceiptCorrection",
    "GoodsReceiptCorrectionCreate",
    "GoodsReceiptCorrectionLineInput",
    "GoodsReceiptCreate",
    "GoodsReceiptLine",
    "GoodsReceiptLineInput",
    "GoodsReceiptSummary",
    "InspectionMode",
    "ReceivingMode",
    "ReceivingModeReason",
    "ReceivingModeSource",
    "ReceivingSettings",
    "ReceivingSettingsUpdate",
    "ResolvedReceivingMode",
    "HealthResponse",
    "InventoryItem",
    "InventoryMovement",
    "LeadTimeBuckets",
    "LeadTimeDistribution",
    "LeadTimeDistributionRow",
    "LoginRequest",
    "Money",
    "MovementType",
    "Nonconformance",
    "NonconformanceCreate",
    "NonconformanceResponse",
    "NonconformanceStatus",
    "OnTimeTrend",
    "OnTimeTrendPoint",
    "OnTimeTrendSeries",
    "OpenPoAging",
    "OpenPoAgingBuckets",
    "OpenPoAgingOrder",
    "Product",
    "ProductCreate",
    "ProductPurchaseOrderLine",
    "ProductUpdate",
    "PromiseConfirmation",
    "RawValue",
    "ScorePoint",
    "Scorecard",
    "ScorecardDimension",
    "ScoringDimension",
    "ScoringWeightAuditEntry",
    "ScoringWeights",
    "ScoringWeightsUpdate",
    "PromiseLine",
    "PromiseStatus",
    "PurchaseOrder",
    "PurchaseOrderCreate",
    "PurchaseOrderLine",
    "PurchaseOrderLineInput",
    "PurchaseOrderStatus",
    "PurchaseOrderSummary",
    "SupplierReceivingMode",
    "SupplierReceivingModeUpdate",
    "Shipment",
    "ShipmentCreate",
    "ShipmentLine",
    "ShipmentLineInput",
    "ShipmentStatus",
    "ShipmentSummary",
    "ShippingMethod",
    "ShippingMethodCreate",
    "ShippingMethodUpdate",
    "ShippingMode",
    "SpendGroupBy",
    "SpendReport",
    "SpendRow",
    "PublicKeyStatus",
    "PublicKeyUsage",
    "Supplier",
    "SupplierCertificate",
    "SupplierCertificateCreate",
    "SupplierCertificateUpdate",
    "SupplierPublicKey",
    "SupplierPublicKeyCreate",
    "SupplierComparison",
    "SupplierComparisonRow",
    "SupplierCreate",
    "SupplierUpdate",
    "UserRole",
    "Warehouse",
    "WeightValue",
]


def _strip_text(value: object) -> object:
    return value.strip() if isinstance(value, str) else value


class PrivateNoteCreate(APIModel):
    body: Annotated[str, BeforeValidator(_strip_text), Field(min_length=1, max_length=4000)]


class PrivateNote(APIModel):
    id: UUID
    body: str
    author_display_name: str
    created_at: datetime


class PublicKeyStatus(StrEnum):
    PENDING = "pending"
    ACTIVE = "active"
    RETIRED = "retired"
    REVOKED = "revoked"


class PublicKeyUsage(StrEnum):
    ENCRYPT_AND_VERIFY = "encrypt_and_verify"
    VERIFY_ONLY = "verify_only"
    NONE = "none"


def _optional_integer_schema(schema: dict[str, object]) -> None:
    title = schema.get("title")
    schema.clear()
    schema["type"] = "integer"
    if isinstance(title, str):
        schema["title"] = title


class SupplierPublicKeyCreate(APIModel):
    armored_public_key: Annotated[str, Field(min_length=1)]
    replaces_id: Annotated[int | None, Field(json_schema_extra=_optional_integer_schema)] = None


class SupplierPublicKey(APIModel):
    id: int
    supplier_id: int
    fingerprint: str
    key_expires_at: Timestamp | None
    algorithm: str
    status: PublicKeyStatus
    usage: PublicKeyUsage
    currently_valid: bool
    created_at: Timestamp
    confirmed_at: Timestamp | None
    revoked_at: Timestamp | None
    replaces_id: int | None
    pending_expires_at: Timestamp | None
