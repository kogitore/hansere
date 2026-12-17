from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '5s'")
    op.create_table(
        "rejection_reasons",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("code", sa.String(length=16), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("requires_note", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("sort_order", sa.Integer(), server_default=sa.text("0"), nullable=False),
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
            "code ~ '^[A-Z0-9-]{1,16}$'",
            name=op.f("ck_rejection_reasons_code_format"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_rejection_reasons")),
        sa.UniqueConstraint("code", name=op.f("uq_rejection_reasons_code")),
    )
    op.execute(
        sa.text(
            "INSERT INTO rejection_reasons (code, name, requires_note, is_active, sort_order) "
            "VALUES "
            "('DMG', '破損', false, true, 10), "
            "('WRONG', '錯料', false, true, 20), "
            "('OVER', '多送', false, true, 30), "
            "('QUAL', '品質不良', false, true, 40), "
            "('OTHER', '其他', true, true, 90)"
        )
    )
    op.add_column(
        "goods_receipts",
        sa.Column("received_by_user_id", sa.BigInteger(), nullable=True),
    )
    op.alter_column(
        "goods_receipts",
        "received_by",
        existing_type=sa.String(length=100),
        type_=sa.String(length=200),
        existing_nullable=False,
    )
    op.create_foreign_key(
        op.f("fk_goods_receipts_received_by_user_id"),
        "goods_receipts",
        "users",
        ["received_by_user_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.add_column(
        "nonconformances",
        sa.Column("rejection_reason_id", sa.BigInteger(), nullable=True),
    )
    op.alter_column(
        "nonconformances",
        "reason",
        existing_type=sa.Text(),
        nullable=True,
    )
    op.create_foreign_key(
        op.f("fk_nonconformances_rejection_reason_id"),
        "nonconformances",
        "rejection_reasons",
        ["rejection_reason_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_index(
        op.f("ix_nonconformances_rejection_reason_id"),
        "nonconformances",
        ["rejection_reason_id"],
        unique=False,
    )


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '5s'")
    op.drop_index(
        op.f("ix_nonconformances_rejection_reason_id"),
        table_name="nonconformances",
    )
    op.drop_constraint(
        op.f("fk_nonconformances_rejection_reason_id"),
        "nonconformances",
        type_="foreignkey",
    )
    op.alter_column(
        "nonconformances",
        "reason",
        existing_type=sa.Text(),
        nullable=False,
    )
    op.drop_column("nonconformances", "rejection_reason_id")
    op.drop_constraint(
        op.f("fk_goods_receipts_received_by_user_id"),
        "goods_receipts",
        type_="foreignkey",
    )
    op.alter_column(
        "goods_receipts",
        "received_by",
        existing_type=sa.String(length=200),
        type_=sa.String(length=100),
        existing_nullable=False,
    )
    op.drop_column("goods_receipts", "received_by_user_id")
    op.drop_table("rejection_reasons")
