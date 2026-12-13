from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_MODES = "('full', 'sampling', 'skip', 'auto')"
_INSPECTION = "('full', 'sampling', 'skip')"
_MOVEMENTS = "('opening', 'receipt', 'adjustment', 'receipt_correction')"
_MOVEMENTS_PREVIOUS = "('opening', 'receipt', 'adjustment')"
_SAMPLE_PAIR = (
    "(sample_quantity IS NULL AND sample_defects IS NULL) OR "
    "(sample_quantity IS NOT NULL AND sample_defects IS NOT NULL "
    "AND sample_quantity >= 1 AND sample_defects >= 0 "
    "AND sample_defects <= sample_quantity AND sample_quantity <= quantity)"
)


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '5s'")
    op.create_table(
        "receiving_settings",
        sa.Column("id", sa.SmallInteger(), nullable=False),
        sa.Column("default_mode", sa.String(length=32), server_default="full", nullable=False),
        sa.Column(
            "auto_skip_threshold",
            sa.Numeric(precision=4, scale=1),
            server_default="80.0",
            nullable=False,
        ),
        sa.Column("sample_percent", sa.Integer(), server_default="10", nullable=False),
        sa.Column("new_supplier_days", sa.Integer(), server_default="90", nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("updated_by_user_id", sa.BigInteger(), nullable=True),
        sa.CheckConstraint("id = 1", name=op.f("ck_receiving_settings_id_singleton")),
        sa.CheckConstraint(
            f"default_mode IN {_MODES}",
            name=op.f("ck_receiving_settings_default_mode"),
        ),
        sa.CheckConstraint(
            "auto_skip_threshold >= 0 AND auto_skip_threshold <= 100",
            name=op.f("ck_receiving_settings_threshold_range"),
        ),
        sa.CheckConstraint(
            "sample_percent >= 1 AND sample_percent <= 100",
            name=op.f("ck_receiving_settings_sample_percent_range"),
        ),
        sa.CheckConstraint(
            "new_supplier_days >= 0 AND new_supplier_days <= 3650",
            name=op.f("ck_receiving_settings_new_supplier_days_range"),
        ),
        sa.ForeignKeyConstraint(
            ["updated_by_user_id"],
            ["users.id"],
            name=op.f("fk_receiving_settings_updated_by_user_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_receiving_settings")),
    )
    op.execute(
        "INSERT INTO receiving_settings "
        "(id, default_mode, auto_skip_threshold, sample_percent, new_supplier_days) "
        "VALUES (1, 'full', 80.0, 10, 90)"
    )
    op.add_column("suppliers", sa.Column("receiving_mode", sa.String(length=32), nullable=True))
    op.create_check_constraint(
        op.f("ck_suppliers_receiving_mode"),
        "suppliers",
        f"receiving_mode IN {_MODES}",
    )
    op.add_column(
        "goods_receipts",
        sa.Column(
            "inspection_mode",
            sa.String(length=32),
            server_default="full",
            nullable=False,
        ),
    )
    op.create_check_constraint(
        op.f("ck_goods_receipts_inspection_mode"),
        "goods_receipts",
        f"inspection_mode IN {_INSPECTION}",
    )
    op.add_column(
        "goods_receipt_lines",
        sa.Column("sample_quantity", sa.Integer(), nullable=True),
    )
    op.add_column(
        "goods_receipt_lines",
        sa.Column("sample_defects", sa.Integer(), nullable=True),
    )
    op.create_check_constraint(
        op.f("ck_goods_receipt_lines_sample_pair"),
        "goods_receipt_lines",
        _SAMPLE_PAIR,
    )
    op.drop_constraint(
        op.f("ck_goods_receipt_lines_quantity_positive"),
        "goods_receipt_lines",
        type_="check",
    )
    op.create_check_constraint(
        op.f("ck_goods_receipt_lines_quantity_nonneg"),
        "goods_receipt_lines",
        "quantity >= 0",
    )
    op.create_table(
        "goods_receipt_corrections",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("goods_receipt_line_id", sa.BigInteger(), nullable=False),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("nonconformance_id", sa.BigInteger(), nullable=True),
        sa.Column("created_by_user_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "kind IN ('rejection', 'shortage')",
            name=op.f("ck_goods_receipt_corrections_kind"),
        ),
        sa.CheckConstraint(
            "quantity > 0",
            name=op.f("ck_goods_receipt_corrections_quantity_positive"),
        ),
        sa.ForeignKeyConstraint(
            ["goods_receipt_line_id"],
            ["goods_receipt_lines.id"],
            name=op.f("fk_goods_receipt_corrections_goods_receipt_line_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["nonconformance_id"],
            ["nonconformances.id"],
            name=op.f("fk_goods_receipt_corrections_nonconformance_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name=op.f("fk_goods_receipt_corrections_created_by_user_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_goods_receipt_corrections")),
    )
    op.create_index(
        op.f("ix_goods_receipt_corrections_goods_receipt_line_id"),
        "goods_receipt_corrections",
        ["goods_receipt_line_id"],
        unique=False,
    )
    op.add_column(
        "inventory_movements",
        sa.Column("goods_receipt_correction_id", sa.BigInteger(), nullable=True),
    )
    op.create_foreign_key(
        op.f("fk_inventory_movements_goods_receipt_correction_id"),
        "inventory_movements",
        "goods_receipt_corrections",
        ["goods_receipt_correction_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_unique_constraint(
        op.f("uq_inventory_movements_goods_receipt_correction_id"),
        "inventory_movements",
        ["goods_receipt_correction_id"],
    )
    op.drop_constraint(
        op.f("ck_inventory_movements_movement_type"),
        "inventory_movements",
        type_="check",
    )
    op.create_check_constraint(
        op.f("ck_inventory_movements_movement_type"),
        "inventory_movements",
        f"movement_type IN {_MOVEMENTS}",
    )


def downgrade() -> None:
    bind = op.get_bind()
    corrections = bind.execute(
        sa.text("SELECT count(*) FROM goods_receipt_corrections")
    ).scalar_one()
    movements = bind.execute(
        sa.text(
            "SELECT count(*) FROM inventory_movements WHERE movement_type = 'receipt_correction'"
        )
    ).scalar_one()
    zeros = bind.execute(
        sa.text("SELECT count(*) FROM goods_receipt_lines WHERE quantity = 0")
    ).scalar_one()
    if corrections or movements or zeros:
        raise RuntimeError(
            "Refusing to downgrade 0008: "
            f"goods_receipt_corrections holds {corrections} row(s), "
            f"receipt_correction movements holds {movements} row(s), "
            f"goods_receipt_lines with quantity 0 holds {zeros} row(s). "
            "Remove them first; this downgrade would destroy or reject them."
        )
    op.drop_constraint(
        op.f("ck_inventory_movements_movement_type"),
        "inventory_movements",
        type_="check",
    )
    op.create_check_constraint(
        op.f("ck_inventory_movements_movement_type"),
        "inventory_movements",
        f"movement_type IN {_MOVEMENTS_PREVIOUS}",
    )
    op.drop_constraint(
        op.f("uq_inventory_movements_goods_receipt_correction_id"),
        "inventory_movements",
        type_="unique",
    )
    op.drop_constraint(
        op.f("fk_inventory_movements_goods_receipt_correction_id"),
        "inventory_movements",
        type_="foreignkey",
    )
    op.drop_column("inventory_movements", "goods_receipt_correction_id")
    op.drop_index(
        op.f("ix_goods_receipt_corrections_goods_receipt_line_id"),
        table_name="goods_receipt_corrections",
    )
    op.drop_table("goods_receipt_corrections")
    op.drop_constraint(
        op.f("ck_goods_receipt_lines_quantity_nonneg"),
        "goods_receipt_lines",
        type_="check",
    )
    op.create_check_constraint(
        op.f("ck_goods_receipt_lines_quantity_positive"),
        "goods_receipt_lines",
        "quantity > 0",
    )
    op.drop_constraint(
        op.f("ck_goods_receipt_lines_sample_pair"),
        "goods_receipt_lines",
        type_="check",
    )
    op.drop_column("goods_receipt_lines", "sample_defects")
    op.drop_column("goods_receipt_lines", "sample_quantity")
    op.drop_constraint(
        op.f("ck_goods_receipts_inspection_mode"),
        "goods_receipts",
        type_="check",
    )
    op.drop_column("goods_receipts", "inspection_mode")
    op.drop_constraint(op.f("ck_suppliers_receiving_mode"), "suppliers", type_="check")
    op.drop_column("suppliers", "receiving_mode")
    op.drop_table("receiving_settings")
