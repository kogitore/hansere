from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DELIVERED_DATE_BACKFILL = """
UPDATE goods_receipts
SET delivered_date = (received_at AT TIME ZONE 'Asia/Taipei')::date
"""

LEAD_TIMES_FROM_APPROVED = """
INSERT INTO lead_times (
    supplier_id,
    product_id,
    shipping_method_id,
    lead_time_days
)
SELECT
    supplier_id,
    product_id,
    shipping_method_id,
    lead_time_days
FROM approved_suppliers
"""

APPROVED_LEAD_BACKFILL = """
UPDATE approved_suppliers AS a
SET lead_time_days = COALESCE(
    (
        SELECT lt.lead_time_days
        FROM lead_times AS lt
        WHERE lt.supplier_id = a.supplier_id
          AND lt.product_id = a.product_id
          AND lt.shipping_method_id IS NOT DISTINCT FROM a.shipping_method_id
    ),
    (
        SELECT lt.lead_time_days
        FROM lead_times AS lt
        WHERE lt.supplier_id = a.supplier_id
          AND lt.product_id = a.product_id
          AND lt.shipping_method_id IS NULL
    ),
    (
        SELECT s.lead_time_days
        FROM suppliers AS s
        WHERE s.id = a.supplier_id
    )
)
"""


REBUILT_LEAD_TIMES = """
SELECT a.supplier_id, a.product_id, a.shipping_method_id, (COALESCE(
        (
            SELECT lt.lead_time_days
            FROM lead_times AS lt
            WHERE lt.supplier_id = a.supplier_id
              AND lt.product_id = a.product_id
              AND lt.shipping_method_id IS NOT DISTINCT FROM a.shipping_method_id
        ),
        (
            SELECT lt.lead_time_days
            FROM lead_times AS lt
            WHERE lt.supplier_id = a.supplier_id
              AND lt.product_id = a.product_id
              AND lt.shipping_method_id IS NULL
        ),
        (
            SELECT s.lead_time_days
            FROM suppliers AS s
            WHERE s.id = a.supplier_id
        )
    )) AS lead_time_days
FROM approved_suppliers AS a
"""

LEAD_TIMES_NOT_REBUILT = """
SELECT count(*) FROM (
    (
        SELECT supplier_id, product_id, shipping_method_id, lead_time_days FROM lead_times
        EXCEPT
        {rebuilt}
    )
    UNION ALL
    (
        {rebuilt}
        EXCEPT
        SELECT supplier_id, product_id, shipping_method_id, lead_time_days FROM lead_times
    )
) AS d
"""

DELIVERED_DATES_NOT_RECOMPUTED = """
SELECT count(*) FROM goods_receipts
WHERE delivered_date IS DISTINCT FROM (received_at AT TIME ZONE 'Asia/Taipei')::date
"""


def upgrade() -> None:
    op.alter_column("purchase_orders", "expected_date", new_column_name="need_by_date")
    op.add_column("goods_receipts", sa.Column("delivered_date", sa.Date(), nullable=True))
    op.execute(sa.text(DELIVERED_DATE_BACKFILL))
    op.alter_column("goods_receipts", "delivered_date", existing_type=sa.Date(), nullable=False)
    op.create_table(
        "lead_times",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("supplier_id", sa.BigInteger(), nullable=False),
        sa.Column("product_id", sa.BigInteger(), nullable=False),
        sa.Column("shipping_method_id", sa.BigInteger(), nullable=True),
        sa.Column("lead_time_days", sa.Integer(), nullable=False),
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
            "lead_time_days >= 0",
            name=op.f("ck_lead_times_lead_time_days_nonneg"),
        ),
        sa.ForeignKeyConstraint(
            ["product_id"],
            ["products.id"],
            name=op.f("fk_lead_times_product_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["shipping_method_id"],
            ["shipping_methods.id"],
            name=op.f("fk_lead_times_shipping_method_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["supplier_id"],
            ["suppliers.id"],
            name=op.f("fk_lead_times_supplier_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_lead_times")),
        sa.UniqueConstraint(
            "supplier_id",
            "product_id",
            "shipping_method_id",
            name=op.f("uq_lead_times_supplier_id_product_id_shipping_method_id"),
            postgresql_nulls_not_distinct=True,
        ),
    )
    op.execute(sa.text(LEAD_TIMES_FROM_APPROVED))
    op.drop_constraint(
        op.f("ck_approved_suppliers_lead_time_days_nonneg"),
        "approved_suppliers",
        type_="check",
    )
    op.drop_column("approved_suppliers", "lead_time_days")


def _refuse_when_user_data_would_be_lost() -> None:
    bind = op.get_bind()
    rebuilt = REBUILT_LEAD_TIMES
    lead_times_lost = bind.execute(
        sa.text(LEAD_TIMES_NOT_REBUILT.format(rebuilt=rebuilt))
    ).scalar_one()
    delivered_dates_lost = bind.execute(sa.text(DELIVERED_DATES_NOT_RECOMPUTED)).scalar_one()
    if lead_times_lost or delivered_dates_lost:
        raise RuntimeError(
            "Refusing to downgrade 0007: "
            f"{lead_times_lost} lead_times row(s) would not be rebuilt from approved_suppliers "
            f"and {delivered_dates_lost} delivered_date value(s) differ from the receipt day. "
            "Export or restore them first; this downgrade would destroy them."
        )


def downgrade() -> None:
    _refuse_when_user_data_would_be_lost()
    op.add_column(
        "approved_suppliers",
        sa.Column("lead_time_days", sa.Integer(), nullable=True),
    )
    op.execute(sa.text(APPROVED_LEAD_BACKFILL))
    op.alter_column(
        "approved_suppliers",
        "lead_time_days",
        existing_type=sa.Integer(),
        nullable=False,
    )
    op.create_check_constraint(
        op.f("ck_approved_suppliers_lead_time_days_nonneg"),
        "approved_suppliers",
        "lead_time_days >= 0",
    )
    op.drop_table("lead_times")
    op.drop_column("goods_receipts", "delivered_date")
    op.alter_column("purchase_orders", "need_by_date", new_column_name="expected_date")
