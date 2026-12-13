from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "supplier_certificates",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("supplier_id", sa.BigInteger(), nullable=False),
        sa.Column("cert_type", sa.String(length=64), nullable=False),
        sa.Column("identifier", sa.String(length=100), nullable=False),
        sa.Column("issued_on", sa.Date(), nullable=True),
        sa.Column("expires_on", sa.Date(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["supplier_id"],
            ["suppliers.id"],
            name=op.f("fk_supplier_certificates_supplier_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_supplier_certificates")),
    )
    op.create_index(
        op.f("ix_supplier_certificates_supplier_id"),
        "supplier_certificates",
        ["supplier_id"],
        unique=False,
    )
    op.create_table(
        "shipments",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("shipment_number", sa.String(length=32), nullable=False),
        sa.Column("purchase_order_id", sa.BigInteger(), nullable=False),
        sa.Column("supplier_id", sa.BigInteger(), nullable=False),
        sa.Column("shipping_method_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "status", sa.String(length=32), server_default=sa.text("'in_transit'"), nullable=False
        ),
        sa.Column("shipped_date", sa.Date(), nullable=False),
        sa.Column("tracking_ref", sa.String(length=100), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_by_user_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('in_transit', 'received', 'cancelled')", name=op.f("ck_shipments_status")
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name=op.f("fk_shipments_created_by_user_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["purchase_order_id"],
            ["purchase_orders.id"],
            name=op.f("fk_shipments_purchase_order_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["shipping_method_id"],
            ["shipping_methods.id"],
            name=op.f("fk_shipments_shipping_method_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["supplier_id"],
            ["suppliers.id"],
            name=op.f("fk_shipments_supplier_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_shipments")),
        sa.UniqueConstraint("shipment_number", name=op.f("uq_shipments_shipment_number")),
    )
    op.create_index(
        op.f("ix_shipments_purchase_order_id"), "shipments", ["purchase_order_id"], unique=False
    )
    op.create_index(op.f("ix_shipments_supplier_id"), "shipments", ["supplier_id"], unique=False)
    op.create_table(
        "po_change_requests",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("purchase_order_id", sa.BigInteger(), nullable=False),
        sa.Column("purchase_order_line_id", sa.BigInteger(), nullable=True),
        sa.Column("field", sa.String(length=32), nullable=False),
        sa.Column("old_value", sa.Text(), nullable=False),
        sa.Column("new_value", sa.Text(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("proposed_by_role", sa.String(length=32), nullable=False),
        sa.Column("proposed_by_user_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "status", sa.String(length=32), server_default=sa.text("'pending'"), nullable=False
        ),
        sa.Column("decided_by_user_id", sa.BigInteger(), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("decision_note", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "field IN ('promised_date', 'quantity_ordered', 'unit_cost')",
            name=op.f("ck_po_change_requests_field"),
        ),
        sa.CheckConstraint(
            "proposed_by_role IN ('core', 'satellite')",
            name=op.f("ck_po_change_requests_proposed_by_role"),
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'accepted', 'rejected', 'withdrawn')",
            name=op.f("ck_po_change_requests_status"),
        ),
        sa.ForeignKeyConstraint(
            ["decided_by_user_id"],
            ["users.id"],
            name=op.f("fk_po_change_requests_decided_by_user_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["proposed_by_user_id"],
            ["users.id"],
            name=op.f("fk_po_change_requests_proposed_by_user_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["purchase_order_id"],
            ["purchase_orders.id"],
            name=op.f("fk_po_change_requests_purchase_order_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["purchase_order_line_id"],
            ["purchase_order_lines.id"],
            name=op.f("fk_po_change_requests_purchase_order_line_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_po_change_requests")),
    )
    op.create_index(
        op.f("ix_po_change_requests_purchase_order_id"),
        "po_change_requests",
        ["purchase_order_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_po_change_requests_purchase_order_line_id"),
        "po_change_requests",
        ["purchase_order_line_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_po_change_requests_purchase_order_line_id_field"),
        "po_change_requests",
        ["purchase_order_line_id", "field"],
        unique=True,
        postgresql_where=sa.text("status = 'pending'"),
    )
    op.create_table(
        "shipment_lines",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("shipment_id", sa.BigInteger(), nullable=False),
        sa.Column("purchase_order_line_id", sa.BigInteger(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("quantity > 0", name=op.f("ck_shipment_lines_quantity_positive")),
        sa.ForeignKeyConstraint(
            ["purchase_order_line_id"],
            ["purchase_order_lines.id"],
            name=op.f("fk_shipment_lines_purchase_order_line_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["shipment_id"],
            ["shipments.id"],
            name=op.f("fk_shipment_lines_shipment_id"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_shipment_lines")),
        sa.UniqueConstraint(
            "shipment_id",
            "purchase_order_line_id",
            name=op.f("uq_shipment_lines_shipment_id_purchase_order_line_id"),
        ),
    )
    op.create_index(
        op.f("ix_shipment_lines_shipment_id"), "shipment_lines", ["shipment_id"], unique=False
    )
    op.create_table(
        "nonconformances",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("ncr_number", sa.String(length=32), nullable=False),
        sa.Column("goods_receipt_line_id", sa.BigInteger(), nullable=False),
        sa.Column("supplier_id", sa.BigInteger(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=32), server_default=sa.text("'open'"), nullable=False),
        sa.Column("supplier_response", sa.Text(), nullable=True),
        sa.Column("responded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_user_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('open', 'responded', 'closed')", name=op.f("ck_nonconformances_status")
        ),
        sa.CheckConstraint("quantity > 0", name=op.f("ck_nonconformances_quantity_positive")),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name=op.f("fk_nonconformances_created_by_user_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["goods_receipt_line_id"],
            ["goods_receipt_lines.id"],
            name=op.f("fk_nonconformances_goods_receipt_line_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["supplier_id"],
            ["suppliers.id"],
            name=op.f("fk_nonconformances_supplier_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_nonconformances")),
        sa.UniqueConstraint("ncr_number", name=op.f("uq_nonconformances_ncr_number")),
    )
    op.create_index(
        op.f("ix_nonconformances_goods_receipt_line_id"),
        "nonconformances",
        ["goods_receipt_line_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_nonconformances_supplier_id"), "nonconformances", ["supplier_id"], unique=False
    )
    op.add_column("goods_receipts", sa.Column("shipment_id", sa.BigInteger(), nullable=True))
    op.create_index(
        op.f("ix_goods_receipts_shipment_id"), "goods_receipts", ["shipment_id"], unique=False
    )
    op.create_foreign_key(
        op.f("fk_goods_receipts_shipment_id"),
        "goods_receipts",
        "shipments",
        ["shipment_id"],
        ["id"],
        ondelete="RESTRICT",
    )


def downgrade() -> None:
    op.drop_constraint(op.f("fk_goods_receipts_shipment_id"), "goods_receipts", type_="foreignkey")
    op.drop_index(op.f("ix_goods_receipts_shipment_id"), table_name="goods_receipts")
    op.drop_column("goods_receipts", "shipment_id")
    op.drop_index(op.f("ix_nonconformances_supplier_id"), table_name="nonconformances")
    op.drop_index(op.f("ix_nonconformances_goods_receipt_line_id"), table_name="nonconformances")
    op.drop_table("nonconformances")
    op.drop_index(op.f("ix_shipment_lines_shipment_id"), table_name="shipment_lines")
    op.drop_table("shipment_lines")
    op.drop_index(
        op.f("ix_po_change_requests_purchase_order_line_id_field"),
        table_name="po_change_requests",
        postgresql_where=sa.text("status = 'pending'"),
    )
    op.drop_index(
        op.f("ix_po_change_requests_purchase_order_line_id"), table_name="po_change_requests"
    )
    op.drop_index(op.f("ix_po_change_requests_purchase_order_id"), table_name="po_change_requests")
    op.drop_table("po_change_requests")
    op.drop_index(op.f("ix_shipments_supplier_id"), table_name="shipments")
    op.drop_index(op.f("ix_shipments_purchase_order_id"), table_name="shipments")
    op.drop_table("shipments")
    op.drop_index(op.f("ix_supplier_certificates_supplier_id"), table_name="supplier_certificates")
    op.drop_table("supplier_certificates")
