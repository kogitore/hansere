from enum import StrEnum


class PurchaseOrderStatus(StrEnum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    PARTIALLY_RECEIVED = "partially_received"
    RECEIVED = "received"
    CANCELLED = "cancelled"


class MovementType(StrEnum):
    OPENING = "opening"
    RECEIPT = "receipt"
    ADJUSTMENT = "adjustment"
    RECEIPT_CORRECTION = "receipt_correction"


class ReceivingMode(StrEnum):
    FULL = "full"
    SAMPLING = "sampling"
    SKIP = "skip"
    AUTO = "auto"


class InspectionMode(StrEnum):
    FULL = "full"
    SAMPLING = "sampling"
    SKIP = "skip"


class CorrectionKind(StrEnum):
    REJECTION = "rejection"
    SHORTAGE = "shortage"


class UserRole(StrEnum):
    CORE = "core"
    SATELLITE = "satellite"


class ShippingMode(StrEnum):
    TRUCK = "truck"
    COURIER = "courier"
    SEA = "sea"
    AIR = "air"
    PICKUP = "pickup"


class ShipmentStatus(StrEnum):
    IN_TRANSIT = "in_transit"
    RECEIVED = "received"
    CANCELLED = "cancelled"


class ChangeField(StrEnum):
    PROMISED_DATE = "promised_date"
    QUANTITY_ORDERED = "quantity_ordered"
    UNIT_COST = "unit_cost"


class ChangeRequestStatus(StrEnum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"


class NonconformanceStatus(StrEnum):
    OPEN = "open"
    RESPONDED = "responded"
    CLOSED = "closed"


class ScoringDimension(StrEnum):
    QUALITY = "quality"
    PRICE = "price"
    ON_TIME = "on_time"
    FILL_RATE = "fill_rate"
    LEAD_TIME = "lead_time"
    LEAD_TIME_STABILITY = "lead_time_stability"


class ScheduleStatus(StrEnum):
    ON_TIME = "on_time"
    LATE = "late"
    NEED_DATE_PASSED = "need_date_passed"
    NO_NEED_DATE = "no_need_date"
    NO_SHIPPING_METHOD = "no_shipping_method"
    CLOSED = "closed"


class EtaSource(StrEnum):
    SHIPMENT = "shipment"
    PROMISED = "promised"
    ORDER = "order"
    COMPUTED = "computed"
    NONE = "none"
    RECEIVED = "received"


class LeadTimeSource(StrEnum):
    ITEM_METHOD = "item_method"
    ITEM = "item"
    SUPPLIER_DEFAULT = "supplier_default"
