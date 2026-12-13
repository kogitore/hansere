from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "shipping_methods",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("mode", sa.String(length=32), nullable=False),
        sa.Column("transit_days_min", sa.Integer(), nullable=False),
        sa.Column("transit_days_max", sa.Integer(), nullable=False),
        sa.Column("is_default", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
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
            "mode IN ('truck', 'courier', 'sea', 'air', 'pickup')",
            name=op.f("ck_shipping_methods_mode"),
        ),
        sa.CheckConstraint(
            "transit_days_max >= 0", name=op.f("ck_shipping_methods_transit_days_max_nonneg")
        ),
        sa.CheckConstraint(
            "transit_days_min <= transit_days_max",
            name=op.f("ck_shipping_methods_transit_days_order"),
        ),
        sa.CheckConstraint(
            "transit_days_min >= 0", name=op.f("ck_shipping_methods_transit_days_min_nonneg")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_shipping_methods")),
        sa.UniqueConstraint("code", name=op.f("uq_shipping_methods_code")),
    )
    op.create_index(
        op.f("ix_shipping_methods_is_default"),
        "shipping_methods",
        ["is_default"],
        unique=True,
        postgresql_where=sa.text("is_default"),
    )
    op.create_table(
        "users",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("username", sa.String(length=64), nullable=False),
        sa.Column("display_name", sa.String(length=200), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False),
        sa.Column("supplier_id", sa.BigInteger(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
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
            "(role = 'core' AND supplier_id IS NULL) "
            "OR (role = 'satellite' AND supplier_id IS NOT NULL)",
            name=op.f("ck_users_role_supplier"),
        ),
        sa.CheckConstraint("role IN ('core', 'satellite')", name=op.f("ck_users_role")),
        sa.ForeignKeyConstraint(
            ["supplier_id"],
            ["suppliers.id"],
            name=op.f("fk_users_supplier_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
        sa.UniqueConstraint("username", name=op.f("uq_users_username")),
    )
    op.create_table(
        "approved_suppliers",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("product_id", sa.BigInteger(), nullable=False),
        sa.Column("supplier_id", sa.BigInteger(), nullable=False),
        sa.Column("unit_price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("lead_time_days", sa.Integer(), nullable=False),
        sa.Column("min_order_qty", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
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
            "lead_time_days >= 0", name=op.f("ck_approved_suppliers_lead_time_days_nonneg")
        ),
        sa.CheckConstraint(
            "min_order_qty >= 1", name=op.f("ck_approved_suppliers_min_order_qty_min")
        ),
        sa.CheckConstraint("unit_price >= 0", name=op.f("ck_approved_suppliers_unit_price_nonneg")),
        sa.ForeignKeyConstraint(
            ["product_id"],
            ["products.id"],
            name=op.f("fk_approved_suppliers_product_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["supplier_id"],
            ["suppliers.id"],
            name=op.f("fk_approved_suppliers_supplier_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_approved_suppliers")),
        sa.UniqueConstraint(
            "product_id", "supplier_id", name=op.f("uq_approved_suppliers_product_id_supplier_id")
        ),
    )
    op.create_table(
        "user_sessions",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("token_hash", sa.CHAR(length=64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_user_sessions_user_id"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user_sessions")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_user_sessions_token_hash")),
    )
    op.create_index(op.f("ix_user_sessions_user_id"), "user_sessions", ["user_id"], unique=False)
    op.add_column(
        "goods_receipt_lines",
        sa.Column("quantity_rejected", sa.Integer(), server_default=sa.text("0"), nullable=False),
    )
    op.create_check_constraint(
        op.f("ck_goods_receipt_lines_quantity_rejected_nonneg"),
        "goods_receipt_lines",
        "quantity_rejected >= 0",
    )
    op.create_check_constraint(
        op.f("ck_goods_receipt_lines_rejected_lte_quantity"),
        "goods_receipt_lines",
        "quantity_rejected <= quantity",
    )
    op.add_column("purchase_order_lines", sa.Column("promised_date", sa.Date(), nullable=True))
    op.add_column(
        "purchase_order_lines", sa.Column("promised_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "purchase_orders", sa.Column("shipping_method_id", sa.BigInteger(), nullable=True)
    )
    op.create_foreign_key(
        op.f("fk_purchase_orders_shipping_method_id"),
        "purchase_orders",
        "shipping_methods",
        ["shipping_method_id"],
        ["id"],
        ondelete="RESTRICT",
    )


def downgrade() -> None:
    op.drop_constraint(
        op.f("fk_purchase_orders_shipping_method_id"), "purchase_orders", type_="foreignkey"
    )
    op.drop_column("purchase_orders", "shipping_method_id")
    op.drop_column("purchase_order_lines", "promised_at")
    op.drop_column("purchase_order_lines", "promised_date")
    op.drop_constraint(
        op.f("ck_goods_receipt_lines_rejected_lte_quantity"), "goods_receipt_lines", type_="check"
    )
    op.drop_constraint(
        op.f("ck_goods_receipt_lines_quantity_rejected_nonneg"),
        "goods_receipt_lines",
        type_="check",
    )
    op.drop_column("goods_receipt_lines", "quantity_rejected")
    op.drop_index(op.f("ix_user_sessions_user_id"), table_name="user_sessions")
    op.drop_table("user_sessions")
    op.drop_table("approved_suppliers")
    op.drop_table("users")
    op.drop_index(
        op.f("ix_shipping_methods_is_default"),
        table_name="shipping_methods",
        postgresql_where=sa.text("is_default"),
    )
    op.drop_table("shipping_methods")
