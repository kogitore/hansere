from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0011"
down_revision: str | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '5s'")
    op.add_column(
        "purchase_orders",
        sa.Column("submitted_by_user_id", sa.BigInteger(), nullable=True),
    )
    op.create_foreign_key(
        op.f("fk_purchase_orders_submitted_by_user_id"),
        "purchase_orders",
        "users",
        ["submitted_by_user_id"],
        ["id"],
        ondelete="RESTRICT",
    )


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '5s'")
    op.drop_constraint(
        op.f("fk_purchase_orders_submitted_by_user_id"),
        "purchase_orders",
        type_="foreignkey",
    )
    op.drop_column("purchase_orders", "submitted_by_user_id")
