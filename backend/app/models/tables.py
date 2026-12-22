from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    CHAR,
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy import (
    false as sa_false,
)
from sqlalchemy import (
    true as sa_true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import (
    Base,
    IdentityMixin,
    created_at_column,
    enum_values_check,
    non_negative,
    positive,
    updated_at_column,
)
from app.models.enums import (
    ChangeField,
    ChangeRequestStatus,
    CorrectionKind,
    InspectionMode,
    MovementType,
    NonconformanceStatus,
    PurchaseOrderStatus,
    ReceivingMode,
    ScoringDimension,
    ShipmentStatus,
    ShippingMode,
    UserRole,
)


class Supplier(IdentityMixin, Base):
    __tablename__ = "suppliers"
    __table_args__ = (
        non_negative("lead_time_days"),
        enum_values_check(
            "receiving_mode",
            tuple(member.value for member in ReceivingMode),
            "receiving_mode",
        ),
    )

    code: Mapped[str] = mapped_column(String(32), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    contact_name: Mapped[str | None] = mapped_column(String(200))
    email: Mapped[str | None] = mapped_column(String(254))
    phone: Mapped[str | None] = mapped_column(String(50))
    lead_time_days: Mapped[int] = mapped_column(Integer, server_default=text("7"))
    receiving_mode: Mapped[ReceivingMode | None] = mapped_column(String(32))
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=sa_true())
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()

    products: Mapped[list[Product]] = relationship(back_populates="default_supplier")
    lead_times: Mapped[list[LeadTime]] = relationship(back_populates="supplier", lazy="selectin")


class Warehouse(IdentityMixin, Base):
    __tablename__ = "warehouses"

    code: Mapped[str] = mapped_column(String(32), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    address: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=sa_true())
    created_at: Mapped[datetime] = created_at_column()


class Product(IdentityMixin, Base):
    __tablename__ = "products"
    __table_args__ = (
        non_negative("standard_cost"),
        non_negative("reorder_point"),
    )

    sku: Mapped[str] = mapped_column(String(64), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    uom: Mapped[str] = mapped_column(String(16), server_default=text("'EA'"))
    standard_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), server_default=text("0"))
    reorder_point: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    default_supplier_id: Mapped[int | None] = mapped_column(
        ForeignKey("suppliers.id", ondelete="SET NULL"),
    )
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=sa_true())
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()

    default_supplier: Mapped[Supplier | None] = relationship(back_populates="products")


class ShippingMethod(IdentityMixin, Base):
    __tablename__ = "shipping_methods"
    __table_args__ = (
        enum_values_check(
            "mode",
            tuple(member.value for member in ShippingMode),
            "mode",
        ),
        non_negative("transit_days_min"),
        non_negative("transit_days_max"),
        CheckConstraint("transit_days_min <= transit_days_max", name="transit_days_order"),
        Index(
            None,
            "is_default",
            unique=True,
            postgresql_where=text("is_default"),
        ),
    )

    code: Mapped[str] = mapped_column(String(32), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    mode: Mapped[ShippingMode] = mapped_column(String(32))
    transit_days_min: Mapped[int] = mapped_column(Integer)
    transit_days_max: Mapped[int] = mapped_column(Integer)
    is_default: Mapped[bool] = mapped_column(Boolean, server_default=sa_false())
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=sa_true())
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()


class PurchaseOrder(IdentityMixin, Base):
    __tablename__ = "purchase_orders"
    __table_args__ = (
        enum_values_check(
            "status",
            tuple(member.value for member in PurchaseOrderStatus),
            "status",
        ),
        UniqueConstraint("id", "supplier_id"),
    )

    po_number: Mapped[str] = mapped_column(String(32), unique=True)
    supplier_id: Mapped[int] = mapped_column(
        ForeignKey("suppliers.id", ondelete="RESTRICT"),
        index=True,
    )
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id", ondelete="RESTRICT"))
    shipping_method_id: Mapped[int | None] = mapped_column(
        ForeignKey("shipping_methods.id", ondelete="RESTRICT"),
    )
    eta_earliest_date: Mapped[date | None] = mapped_column(Date)
    eta_latest_date: Mapped[date | None] = mapped_column(Date)
    status: Mapped[PurchaseOrderStatus] = mapped_column(
        String(32),
        server_default=text("'draft'"),
        index=True,
    )
    order_date: Mapped[date] = mapped_column(Date, server_default=text("CURRENT_DATE"))
    need_by_date: Mapped[date | None] = mapped_column(Date)
    notes: Mapped[str | None] = mapped_column(Text)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    submitted_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
    )
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()

    supplier: Mapped[Supplier] = relationship()
    warehouse: Mapped[Warehouse] = relationship()
    shipping_method: Mapped[ShippingMethod | None] = relationship()
    submitted_by_user: Mapped[User | None] = relationship()
    lines: Mapped[list[PurchaseOrderLine]] = relationship(
        back_populates="purchase_order",
        cascade="all, delete-orphan",
        order_by="PurchaseOrderLine.line_no",
    )
    receipts: Mapped[list[GoodsReceipt]] = relationship(back_populates="purchase_order")


class PurchaseOrderLine(IdentityMixin, Base):
    __tablename__ = "purchase_order_lines"
    __table_args__ = (
        CheckConstraint("line_no >= 1", name="line_no_min"),
        positive("quantity_ordered"),
        non_negative("quantity_received"),
        non_negative("unit_cost"),
        CheckConstraint("quantity_received <= quantity_ordered", name="received_lte_ordered"),
        UniqueConstraint("purchase_order_id", "line_no"),
        UniqueConstraint("purchase_order_id", "product_id"),
    )

    purchase_order_id: Mapped[int] = mapped_column(
        ForeignKey("purchase_orders.id", ondelete="CASCADE"),
        index=True,
    )
    line_no: Mapped[int] = mapped_column(Integer)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="RESTRICT"))
    quantity_ordered: Mapped[int] = mapped_column(Integer)
    quantity_received: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    promised_date: Mapped[date | None] = mapped_column(Date)
    promised_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    purchase_order: Mapped[PurchaseOrder] = relationship(back_populates="lines")
    product: Mapped[Product] = relationship()


class GoodsReceipt(IdentityMixin, Base):
    __tablename__ = "goods_receipts"
    __table_args__ = (
        enum_values_check(
            "inspection_mode",
            tuple(member.value for member in InspectionMode),
            "inspection_mode",
        ),
    )

    receipt_number: Mapped[str] = mapped_column(String(32), unique=True)
    purchase_order_id: Mapped[int] = mapped_column(
        ForeignKey("purchase_orders.id", ondelete="RESTRICT"),
        index=True,
    )
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id", ondelete="RESTRICT"))
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )
    delivered_date: Mapped[date] = mapped_column(Date)
    received_by: Mapped[str] = mapped_column(String(200))
    received_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
    )
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = created_at_column()
    shipment_id: Mapped[int | None] = mapped_column(
        ForeignKey("shipments.id", ondelete="RESTRICT"),
        index=True,
    )
    inspection_mode: Mapped[InspectionMode] = mapped_column(
        String(32),
        default=InspectionMode.FULL,
        server_default=text("'full'"),
    )

    purchase_order: Mapped[PurchaseOrder] = relationship(back_populates="receipts")
    warehouse: Mapped[Warehouse] = relationship()
    received_by_user: Mapped[User | None] = relationship()
    lines: Mapped[list[GoodsReceiptLine]] = relationship(
        back_populates="goods_receipt",
        cascade="all, delete-orphan",
    )
    shipment: Mapped[Shipment | None] = relationship(back_populates="receipts")


class GoodsReceiptLine(IdentityMixin, Base):
    __tablename__ = "goods_receipt_lines"
    __table_args__ = (
        non_negative("quantity"),
        non_negative("quantity_rejected"),
        CheckConstraint("quantity_rejected <= quantity", name="rejected_lte_quantity"),
        CheckConstraint(
            "(sample_quantity IS NULL AND sample_defects IS NULL) OR "
            "(sample_quantity IS NOT NULL AND sample_defects IS NOT NULL "
            "AND sample_quantity >= 1 AND sample_defects >= 0 "
            "AND sample_defects <= sample_quantity AND sample_quantity <= quantity)",
            name="sample_pair",
        ),
        UniqueConstraint("goods_receipt_id", "purchase_order_line_id"),
    )

    goods_receipt_id: Mapped[int] = mapped_column(
        ForeignKey("goods_receipts.id", ondelete="CASCADE"),
        index=True,
    )
    purchase_order_line_id: Mapped[int] = mapped_column(
        ForeignKey("purchase_order_lines.id", ondelete="RESTRICT"),
    )
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="RESTRICT"))
    quantity: Mapped[int] = mapped_column(Integer)
    quantity_rejected: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    sample_quantity: Mapped[int | None] = mapped_column(Integer)
    sample_defects: Mapped[int | None] = mapped_column(Integer)

    goods_receipt: Mapped[GoodsReceipt] = relationship(back_populates="lines")
    purchase_order_line: Mapped[PurchaseOrderLine] = relationship()
    product: Mapped[Product] = relationship()
    corrections: Mapped[list[GoodsReceiptCorrection]] = relationship(
        back_populates="goods_receipt_line"
    )


class GoodsReceiptCorrection(IdentityMixin, Base):
    __tablename__ = "goods_receipt_corrections"
    __table_args__ = (
        enum_values_check(
            "kind",
            tuple(member.value for member in CorrectionKind),
            "kind",
        ),
        positive("quantity"),
    )

    goods_receipt_line_id: Mapped[int] = mapped_column(
        ForeignKey("goods_receipt_lines.id", ondelete="RESTRICT"),
        index=True,
    )
    kind: Mapped[CorrectionKind] = mapped_column(String(32))
    quantity: Mapped[int] = mapped_column(Integer)
    reason: Mapped[str | None] = mapped_column(Text)
    nonconformance_id: Mapped[int | None] = mapped_column(
        ForeignKey("nonconformances.id", ondelete="RESTRICT"),
    )
    created_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = created_at_column()

    goods_receipt_line: Mapped[GoodsReceiptLine] = relationship(back_populates="corrections")
    created_by: Mapped[User] = relationship()


class ReceivingSettings(Base):
    __tablename__ = "receiving_settings"
    __table_args__ = (
        CheckConstraint("id = 1", name="id_singleton"),
        enum_values_check(
            "default_mode",
            tuple(member.value for member in ReceivingMode),
            "default_mode",
        ),
        CheckConstraint(
            "auto_skip_threshold >= 0 AND auto_skip_threshold <= 100",
            name="threshold_range",
        ),
        CheckConstraint(
            "sample_percent >= 1 AND sample_percent <= 100",
            name="sample_percent_range",
        ),
        CheckConstraint(
            "new_supplier_days >= 0 AND new_supplier_days <= 3650",
            name="new_supplier_days_range",
        ),
    )

    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    default_mode: Mapped[ReceivingMode] = mapped_column(String(32), server_default=text("'full'"))
    auto_skip_threshold: Mapped[Decimal] = mapped_column(Numeric(4, 1), server_default=text("80.0"))
    sample_percent: Mapped[int] = mapped_column(Integer, server_default=text("10"))
    new_supplier_days: Mapped[int] = mapped_column(Integer, server_default=text("90"))
    updated_at: Mapped[datetime] = updated_at_column()
    updated_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
    )


class InventoryBalance(IdentityMixin, Base):
    __tablename__ = "inventory_balances"
    __table_args__ = (
        non_negative("quantity_on_hand"),
        UniqueConstraint("product_id", "warehouse_id"),
    )

    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="RESTRICT"))
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id", ondelete="RESTRICT"))
    quantity_on_hand: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    updated_at: Mapped[datetime] = updated_at_column()

    product: Mapped[Product] = relationship()
    warehouse: Mapped[Warehouse] = relationship()


class InventoryMovement(IdentityMixin, Base):
    __tablename__ = "inventory_movements"
    __table_args__ = (
        enum_values_check(
            "movement_type",
            tuple(member.value for member in MovementType),
            "movement_type",
        ),
        CheckConstraint("quantity <> 0", name="quantity_nonzero"),
        non_negative("balance_after"),
        Index(None, "product_id", "warehouse_id", "created_at"),
    )

    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="RESTRICT"))
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id", ondelete="RESTRICT"))
    movement_type: Mapped[MovementType] = mapped_column(String(32))
    quantity: Mapped[int] = mapped_column(Integer)
    balance_after: Mapped[int] = mapped_column(Integer)
    goods_receipt_line_id: Mapped[int | None] = mapped_column(
        ForeignKey("goods_receipt_lines.id", ondelete="RESTRICT"),
        unique=True,
    )
    goods_receipt_correction_id: Mapped[int | None] = mapped_column(
        ForeignKey("goods_receipt_corrections.id", ondelete="RESTRICT"),
        unique=True,
    )
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = created_at_column()

    product: Mapped[Product] = relationship()
    warehouse: Mapped[Warehouse] = relationship()
    goods_receipt_line: Mapped[GoodsReceiptLine | None] = relationship()
    goods_receipt_correction: Mapped[GoodsReceiptCorrection | None] = relationship()


class User(IdentityMixin, Base):
    __tablename__ = "users"
    __table_args__ = (
        enum_values_check(
            "role",
            tuple(member.value for member in UserRole),
            "role",
        ),
        CheckConstraint(
            "(role = 'core' AND supplier_id IS NULL) "
            "OR (role = 'satellite' AND supplier_id IS NOT NULL)",
            name="role_supplier",
        ),
    )

    username: Mapped[str] = mapped_column(String(64), unique=True)
    display_name: Mapped[str] = mapped_column(String(200))
    password_hash: Mapped[str] = mapped_column(Text)
    role: Mapped[UserRole] = mapped_column(String(32))
    supplier_id: Mapped[int | None] = mapped_column(
        ForeignKey("suppliers.id", ondelete="RESTRICT"),
    )
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=sa_true())
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()

    supplier: Mapped[Supplier | None] = relationship()


class UserSession(IdentityMixin, Base):
    __tablename__ = "user_sessions"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )
    token_hash: Mapped[str] = mapped_column(CHAR(64), unique=True)
    created_at: Mapped[datetime] = created_at_column()
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    user: Mapped[User] = relationship()


class ApiToken(IdentityMixin, Base):
    __tablename__ = "api_tokens"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )
    token_hash: Mapped[str] = mapped_column(CHAR(64), unique=True)
    token_prefix: Mapped[str] = mapped_column(String(8))
    label: Mapped[str] = mapped_column(String(200))
    can_read: Mapped[bool] = mapped_column(Boolean)
    can_write: Mapped[bool] = mapped_column(Boolean)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at_column()
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    user: Mapped[User] = relationship()


class McpCallLog(IdentityMixin, Base):
    __tablename__ = "mcp_call_log"
    __table_args__ = (
        CheckConstraint(
            "api_token_id IS NULL OR guest_session_id IS NULL",
            name="one_identity",
        ),
        CheckConstraint("access IN ('read', 'write')", name="access"),
    )

    api_token_id: Mapped[int | None] = mapped_column(BigInteger)
    guest_session_id: Mapped[int | None] = mapped_column(BigInteger)
    user_id: Mapped[int | None] = mapped_column(BigInteger)
    role: Mapped[str | None] = mapped_column(String(32))
    tenant: Mapped[str] = mapped_column(String(64))
    supplier_id: Mapped[int | None] = mapped_column(BigInteger)
    tool: Mapped[str] = mapped_column(String(80))
    access: Mapped[str] = mapped_column(String(16))
    outcome: Mapped[str] = mapped_column(String(80))
    request_id: Mapped[str] = mapped_column(String(80))
    created_at: Mapped[datetime] = created_at_column()


class ApprovedSupplier(IdentityMixin, Base):
    __tablename__ = "approved_suppliers"
    __table_args__ = (
        non_negative("unit_price"),
        CheckConstraint("min_order_qty >= 1", name="min_order_qty_min"),
        UniqueConstraint("product_id", "supplier_id"),
    )

    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="RESTRICT"))
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id", ondelete="RESTRICT"))
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    min_order_qty: Mapped[int] = mapped_column(Integer, server_default=text("1"))
    shipping_method_id: Mapped[int | None] = mapped_column(
        ForeignKey("shipping_methods.id", ondelete="RESTRICT"),
    )
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=sa_true())
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()

    product: Mapped[Product] = relationship()
    supplier: Mapped[Supplier] = relationship()
    shipping_method: Mapped[ShippingMethod | None] = relationship()


class LeadTime(IdentityMixin, Base):
    __tablename__ = "lead_times"
    __table_args__ = (
        non_negative("lead_time_days"),
        UniqueConstraint(
            "supplier_id",
            "product_id",
            "shipping_method_id",
            postgresql_nulls_not_distinct=True,
        ),
    )

    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id", ondelete="RESTRICT"))
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="RESTRICT"))
    shipping_method_id: Mapped[int | None] = mapped_column(
        ForeignKey("shipping_methods.id", ondelete="RESTRICT"),
    )
    lead_time_days: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()

    supplier: Mapped[Supplier] = relationship(back_populates="lead_times")
    product: Mapped[Product] = relationship()
    shipping_method: Mapped[ShippingMethod | None] = relationship()


class Shipment(IdentityMixin, Base):
    __tablename__ = "shipments"
    __table_args__ = (
        enum_values_check(
            "status",
            tuple(member.value for member in ShipmentStatus),
            "status",
        ),
    )

    shipment_number: Mapped[str] = mapped_column(String(32), unique=True)
    purchase_order_id: Mapped[int] = mapped_column(
        ForeignKey("purchase_orders.id", ondelete="RESTRICT"),
        index=True,
    )
    supplier_id: Mapped[int] = mapped_column(
        ForeignKey("suppliers.id", ondelete="RESTRICT"),
        index=True,
    )
    shipping_method_id: Mapped[int] = mapped_column(
        ForeignKey("shipping_methods.id", ondelete="RESTRICT"),
    )
    status: Mapped[ShipmentStatus] = mapped_column(
        String(32),
        server_default=text("'in_transit'"),
    )
    shipped_date: Mapped[date] = mapped_column(Date)
    eta_earliest_date: Mapped[date] = mapped_column(Date)
    eta_latest_date: Mapped[date] = mapped_column(Date)
    tracking_ref: Mapped[str | None] = mapped_column(String(100))
    notes: Mapped[str | None] = mapped_column(Text)
    created_by_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
    )
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()

    purchase_order: Mapped[PurchaseOrder] = relationship()
    supplier: Mapped[Supplier] = relationship()
    shipping_method: Mapped[ShippingMethod] = relationship()
    created_by: Mapped[User] = relationship()
    lines: Mapped[list[ShipmentLine]] = relationship(
        back_populates="shipment",
        cascade="all, delete-orphan",
    )
    receipts: Mapped[list[GoodsReceipt]] = relationship(back_populates="shipment")


class ShipmentLine(IdentityMixin, Base):
    __tablename__ = "shipment_lines"
    __table_args__ = (
        positive("quantity"),
        UniqueConstraint("shipment_id", "purchase_order_line_id"),
    )

    shipment_id: Mapped[int] = mapped_column(
        ForeignKey("shipments.id", ondelete="CASCADE"),
        index=True,
    )
    purchase_order_line_id: Mapped[int] = mapped_column(
        ForeignKey("purchase_order_lines.id", ondelete="RESTRICT"),
    )
    quantity: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = created_at_column()

    shipment: Mapped[Shipment] = relationship(back_populates="lines")
    purchase_order_line: Mapped[PurchaseOrderLine] = relationship()


class PoChangeRequest(IdentityMixin, Base):
    __tablename__ = "po_change_requests"
    __table_args__ = (
        enum_values_check(
            "field",
            tuple(member.value for member in ChangeField),
            "field",
        ),
        enum_values_check(
            "proposed_by_role",
            tuple(member.value for member in UserRole),
            "proposed_by_role",
        ),
        enum_values_check(
            "status",
            tuple(member.value for member in ChangeRequestStatus),
            "status",
        ),
        Index(
            None,
            "purchase_order_line_id",
            "field",
            unique=True,
            postgresql_where=text("status = 'pending'"),
        ),
    )

    purchase_order_id: Mapped[int] = mapped_column(
        ForeignKey("purchase_orders.id", ondelete="RESTRICT"),
        index=True,
    )
    purchase_order_line_id: Mapped[int | None] = mapped_column(
        ForeignKey("purchase_order_lines.id", ondelete="RESTRICT"),
        index=True,
    )
    field: Mapped[ChangeField] = mapped_column(String(32))
    old_value: Mapped[str] = mapped_column(Text)
    new_value: Mapped[str] = mapped_column(Text)
    reason: Mapped[str] = mapped_column(Text)
    proposed_by_role: Mapped[UserRole] = mapped_column(String(32))
    proposed_by_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
    )
    status: Mapped[ChangeRequestStatus] = mapped_column(
        String(32),
        server_default=text("'pending'"),
    )
    decided_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
    )
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decision_note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()

    purchase_order: Mapped[PurchaseOrder] = relationship()
    purchase_order_line: Mapped[PurchaseOrderLine | None] = relationship()
    proposed_by: Mapped[User] = relationship(foreign_keys=[proposed_by_user_id])
    decided_by: Mapped[User | None] = relationship(foreign_keys=[decided_by_user_id])


class RejectionReason(IdentityMixin, Base):
    __tablename__ = "rejection_reasons"
    __table_args__ = (CheckConstraint("code ~ '^[A-Z0-9-]{1,16}$'", name="code_format"),)

    code: Mapped[str] = mapped_column(String(16), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    requires_note: Mapped[bool] = mapped_column(Boolean, server_default=sa_false())
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=sa_true())
    sort_order: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()


class Nonconformance(IdentityMixin, Base):
    __tablename__ = "nonconformances"
    __table_args__ = (
        positive("quantity"),
        enum_values_check(
            "status",
            tuple(member.value for member in NonconformanceStatus),
            "status",
        ),
    )

    ncr_number: Mapped[str] = mapped_column(String(32), unique=True)
    goods_receipt_line_id: Mapped[int] = mapped_column(
        ForeignKey("goods_receipt_lines.id", ondelete="RESTRICT"),
        index=True,
    )
    supplier_id: Mapped[int] = mapped_column(
        ForeignKey("suppliers.id", ondelete="RESTRICT"),
        index=True,
    )
    quantity: Mapped[int] = mapped_column(Integer)
    rejection_reason_id: Mapped[int | None] = mapped_column(
        ForeignKey("rejection_reasons.id", ondelete="RESTRICT"),
        index=True,
    )
    reason: Mapped[str | None] = mapped_column(Text)
    status: Mapped[NonconformanceStatus] = mapped_column(
        String(32),
        server_default=text("'open'"),
    )
    supplier_response: Mapped[str | None] = mapped_column(Text)
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
    )
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()

    goods_receipt_line: Mapped[GoodsReceiptLine] = relationship()
    supplier: Mapped[Supplier] = relationship()
    rejection_reason: Mapped[RejectionReason | None] = relationship()
    created_by: Mapped[User] = relationship()


class SupplierCertificate(IdentityMixin, Base):
    __tablename__ = "supplier_certificates"

    supplier_id: Mapped[int] = mapped_column(
        ForeignKey("suppliers.id", ondelete="RESTRICT"),
        index=True,
    )
    cert_type: Mapped[str] = mapped_column(String(64))
    identifier: Mapped[str] = mapped_column(String(100))
    issued_on: Mapped[date | None] = mapped_column(Date)
    expires_on: Mapped[date] = mapped_column(Date)
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()

    supplier: Mapped[Supplier] = relationship()


_SCORING_DIMENSIONS = tuple(member.value for member in ScoringDimension)


class ScoringWeight(Base):
    __tablename__ = "scoring_weights"
    __table_args__ = (
        enum_values_check("dimension", _SCORING_DIMENSIONS, "dimension"),
        non_negative("weight"),
        CheckConstraint("weight <= 100", name="weight_max"),
    )

    dimension: Mapped[ScoringDimension] = mapped_column(String(32), primary_key=True)
    weight: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    updated_at: Mapped[datetime] = updated_at_column()
    updated_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
    )


class ScoringWeightAudit(IdentityMixin, Base):
    __tablename__ = "scoring_weight_audit"
    __table_args__ = (enum_values_check("dimension", _SCORING_DIMENSIONS, "dimension"),)

    change_set_id: Mapped[UUID] = mapped_column(Uuid, index=True)
    dimension: Mapped[ScoringDimension] = mapped_column(String(32))
    old_weight: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    new_weight: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    changed_by_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
    )
    changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )


class PrivateNote(Base):
    __tablename__ = "private_notes"
    __table_args__ = (
        enum_values_check("author_side", ("core", "satellite"), "author_side"),
        CheckConstraint(
            "(author_side = 'core' AND owner_supplier_id IS NULL) "
            "OR (author_side = 'satellite' AND owner_supplier_id IS NOT NULL)",
            name="author_owner",
        ),
        CheckConstraint(
            "(supplier_id IS NOT NULL AND purchase_order_id IS NULL "
            "AND supplier_id = subject_supplier_id) "
            "OR (supplier_id IS NULL AND purchase_order_id IS NOT NULL)",
            name="one_subject",
        ),
        CheckConstraint(
            "char_length(body) BETWEEN 1 AND 4000 AND char_length(btrim(body)) >= 1",
            name="body",
        ),
        ForeignKeyConstraint(
            ["purchase_order_id", "subject_supplier_id"],
            ["purchase_orders.id", "purchase_orders.supplier_id"],
            ondelete="RESTRICT",
            onupdate="CASCADE",
        ),
        Index(
            None,
            "supplier_id",
            "author_side",
            "created_at",
            "id",
            postgresql_where=text("supplier_id IS NOT NULL"),
        ),
        Index(
            None,
            "purchase_order_id",
            "author_side",
            "created_at",
            "id",
            postgresql_where=text("purchase_order_id IS NOT NULL"),
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    author_side: Mapped[str] = mapped_column(String(32))
    owner_supplier_id: Mapped[int | None] = mapped_column(
        ForeignKey("suppliers.id", ondelete="RESTRICT"),
    )
    subject_supplier_id: Mapped[int] = mapped_column(
        ForeignKey("suppliers.id", ondelete="RESTRICT"),
    )
    supplier_id: Mapped[int | None] = mapped_column(
        ForeignKey("suppliers.id", ondelete="RESTRICT"),
    )
    purchase_order_id: Mapped[int | None] = mapped_column(BigInteger)
    author_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = created_at_column()

    author: Mapped[User] = relationship()


_PUBLIC_KEY_STATUSES = ("pending", "active", "retired", "revoked")
_OPENPGP_ACTIONS = (
    "upload",
    "replace",
    "revoke",
    "confirm",
    "reject",
    "encrypt",
    "verify",
    "decrypt",
)
_HELD_FINGERPRINT = (
    "confirmed_at IS NOT NULL OR "
    "(status = 'pending' AND revoked_at IS NULL AND pending_expires_at IS NOT NULL)"
)


class SupplierPublicKey(IdentityMixin, Base):
    __tablename__ = "supplier_public_keys"
    __table_args__ = (
        enum_values_check("status", _PUBLIC_KEY_STATUSES, "status"),
        CheckConstraint("fingerprint ~ '^[0-9a-f]{40}$'", name="fingerprint"),
        Index(
            "uq_supplier_public_keys_one_active",
            "supplier_id",
            unique=True,
            postgresql_where=text("status = 'active'"),
        ),
        Index(
            "uq_supplier_public_keys_fingerprint_held",
            "fingerprint",
            unique=True,
            postgresql_where=text(_HELD_FINGERPRINT),
        ),
    )

    supplier_id: Mapped[int] = mapped_column(
        ForeignKey("suppliers.id", ondelete="RESTRICT"),
        index=True,
    )
    armored_public_key: Mapped[str] = mapped_column(Text)
    fingerprint: Mapped[str] = mapped_column(String(40))
    key_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    algorithm: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(16))
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = created_at_column()
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    confirmed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    replaces_id: Mapped[int | None] = mapped_column(
        ForeignKey("supplier_public_keys.id", ondelete="RESTRICT"),
    )
    pending_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class OpenPgpAudit(IdentityMixin, Base):
    __tablename__ = "openpgp_audit"
    __table_args__ = (
        enum_values_check("action", _OPENPGP_ACTIONS, "action"),
        enum_values_check("outcome", ("success", "failure"), "outcome"),
        CheckConstraint(
            "fingerprint IS NULL OR fingerprint ~ '^[0-9a-f]{40}$'",
            name="fingerprint",
        ),
    )

    created_at: Mapped[datetime] = created_at_column()
    actor_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    supplier_id: Mapped[int | None] = mapped_column(ForeignKey("suppliers.id", ondelete="RESTRICT"))
    action: Mapped[str] = mapped_column(String(16))
    outcome: Mapped[str] = mapped_column(String(16))
    failure_class: Mapped[str | None] = mapped_column(String(64))
    fingerprint: Mapped[str | None] = mapped_column(String(40))
    object_kind: Mapped[str] = mapped_column(String(64))
    object_id: Mapped[int | None] = mapped_column(BigInteger)
