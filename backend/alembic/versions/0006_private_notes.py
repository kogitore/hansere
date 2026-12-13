from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '5s'")
    op.create_unique_constraint(
        op.f("uq_purchase_orders_id_supplier_id"),
        "purchase_orders",
        ["id", "supplier_id"],
    )
    op.create_table(
        "private_notes",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("author_side", sa.String(length=32), nullable=False),
        sa.Column("owner_supplier_id", sa.BigInteger(), nullable=True),
        sa.Column("subject_supplier_id", sa.BigInteger(), nullable=False),
        sa.Column("supplier_id", sa.BigInteger(), nullable=True),
        sa.Column("purchase_order_id", sa.BigInteger(), nullable=True),
        sa.Column("author_user_id", sa.BigInteger(), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "author_side IN ('core', 'satellite')",
            name=op.f("ck_private_notes_author_side"),
        ),
        sa.CheckConstraint(
            "(author_side = 'core' AND owner_supplier_id IS NULL) "
            "OR (author_side = 'satellite' AND owner_supplier_id IS NOT NULL)",
            name=op.f("ck_private_notes_author_owner"),
        ),
        sa.CheckConstraint(
            "(supplier_id IS NOT NULL AND purchase_order_id IS NULL "
            "AND supplier_id = subject_supplier_id) "
            "OR (supplier_id IS NULL AND purchase_order_id IS NOT NULL)",
            name=op.f("ck_private_notes_one_subject"),
        ),
        sa.CheckConstraint(
            "char_length(body) BETWEEN 1 AND 4000 AND char_length(btrim(body)) >= 1",
            name=op.f("ck_private_notes_body"),
        ),
        sa.ForeignKeyConstraint(
            ["owner_supplier_id"],
            ["suppliers.id"],
            name=op.f("fk_private_notes_owner_supplier_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["subject_supplier_id"],
            ["suppliers.id"],
            name=op.f("fk_private_notes_subject_supplier_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["supplier_id"],
            ["suppliers.id"],
            name=op.f("fk_private_notes_supplier_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["author_user_id"],
            ["users.id"],
            name=op.f("fk_private_notes_author_user_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["purchase_order_id", "subject_supplier_id"],
            ["purchase_orders.id", "purchase_orders.supplier_id"],
            name=op.f("fk_private_notes_purchase_order_id_subject_supplier_id"),
            ondelete="RESTRICT",
            onupdate="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_private_notes")),
    )
    op.create_index(
        op.f("ix_private_notes_supplier_id_author_side_created_at_id"),
        "private_notes",
        ["supplier_id", "author_side", "created_at", "id"],
        unique=False,
        postgresql_where=sa.text("supplier_id IS NOT NULL"),
    )
    op.create_index(
        op.f("ix_private_notes_purchase_order_id_author_side_created_at_id"),
        "private_notes",
        ["purchase_order_id", "author_side", "created_at", "id"],
        unique=False,
        postgresql_where=sa.text("purchase_order_id IS NOT NULL"),
    )


def downgrade() -> None:
    held = (
        op.get_bind()
        .execute(sa.select(sa.func.count()).select_from(sa.table("private_notes")))
        .scalar_one()
    )
    if held:
        raise RuntimeError(
            f"Refusing to downgrade 0006: private_notes holds {held} row(s). "
            "Export or delete them first; this downgrade would destroy them."
        )
    op.drop_table("private_notes")
    op.drop_constraint(
        op.f("uq_purchase_orders_id_supplier_id"),
        "purchase_orders",
        type_="unique",
    )
