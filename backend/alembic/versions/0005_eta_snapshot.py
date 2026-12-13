from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PO_ETA_BACKFILL = """
UPDATE purchase_orders AS po
SET
    eta_earliest_date = (
        CASE
            WHEN po.submitted_at IS NULL THEN po.order_date
            ELSE (po.submitted_at AT TIME ZONE 'Asia/Taipei')::date
        END
        + s.lead_time_days
        + m.transit_days_min
    ),
    eta_latest_date = (
        CASE
            WHEN po.submitted_at IS NULL THEN po.order_date
            ELSE (po.submitted_at AT TIME ZONE 'Asia/Taipei')::date
        END
        + s.lead_time_days
        + m.transit_days_max
    )
FROM suppliers AS s, shipping_methods AS m
WHERE po.status <> 'draft'
  AND po.shipping_method_id IS NOT NULL
  AND s.id = po.supplier_id
  AND m.id = po.shipping_method_id
"""

SHIPMENT_ETA_BACKFILL = """
UPDATE shipments AS sh
SET
    eta_earliest_date = sh.shipped_date + m.transit_days_min,
    eta_latest_date = sh.shipped_date + m.transit_days_max
FROM shipping_methods AS m
WHERE m.id = sh.shipping_method_id
"""

APPROVED_SUPPLIER_METHOD_BACKFILL = """
UPDATE approved_suppliers AS a
SET shipping_method_id = m.id
FROM suppliers AS s
JOIN shipping_methods AS m
    ON m.code = CASE s.code
        WHEN 'ACME' THEN 'TRUCK'
        WHEN 'HARBOR' THEN 'COURIER'
        WHEN 'NORTH' THEN 'SEA'
        WHEN 'ORBIT' THEN 'AIR'
        WHEN 'LINEN' THEN 'TRUCK'
    END
WHERE a.supplier_id = s.id
"""


def upgrade() -> None:
    op.add_column("purchase_orders", sa.Column("eta_earliest_date", sa.Date(), nullable=True))
    op.add_column("purchase_orders", sa.Column("eta_latest_date", sa.Date(), nullable=True))
    op.add_column("shipments", sa.Column("eta_earliest_date", sa.Date(), nullable=True))
    op.add_column("shipments", sa.Column("eta_latest_date", sa.Date(), nullable=True))
    op.add_column(
        "approved_suppliers",
        sa.Column("shipping_method_id", sa.BigInteger(), nullable=True),
    )
    op.create_foreign_key(
        op.f("fk_approved_suppliers_shipping_method_id"),
        "approved_suppliers",
        "shipping_methods",
        ["shipping_method_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.execute(sa.text(PO_ETA_BACKFILL))
    op.execute(sa.text(SHIPMENT_ETA_BACKFILL))
    op.execute(sa.text(APPROVED_SUPPLIER_METHOD_BACKFILL))
    op.alter_column("shipments", "eta_earliest_date", existing_type=sa.Date(), nullable=False)
    op.alter_column("shipments", "eta_latest_date", existing_type=sa.Date(), nullable=False)


def downgrade() -> None:
    op.drop_constraint(
        op.f("fk_approved_suppliers_shipping_method_id"),
        "approved_suppliers",
        type_="foreignkey",
    )
    op.drop_column("approved_suppliers", "shipping_method_id")
    op.drop_column("shipments", "eta_latest_date")
    op.drop_column("shipments", "eta_earliest_date")
    op.drop_column("purchase_orders", "eta_latest_date")
    op.drop_column("purchase_orders", "eta_earliest_date")
