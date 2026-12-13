from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "scoring_weight_audit",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("change_set_id", sa.Uuid(), nullable=False),
        sa.Column("dimension", sa.String(length=32), nullable=False),
        sa.Column("old_weight", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("new_weight", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("changed_by_user_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "changed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "dimension IN ('quality', 'price', 'on_time', 'fill_rate', "
            "'lead_time', 'lead_time_stability')",
            name=op.f("ck_scoring_weight_audit_dimension"),
        ),
        sa.ForeignKeyConstraint(
            ["changed_by_user_id"],
            ["users.id"],
            name=op.f("fk_scoring_weight_audit_changed_by_user_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_scoring_weight_audit")),
    )
    op.create_index(
        op.f("ix_scoring_weight_audit_change_set_id"),
        "scoring_weight_audit",
        ["change_set_id"],
        unique=False,
    )
    op.create_table(
        "scoring_weights",
        sa.Column("dimension", sa.String(length=32), nullable=False),
        sa.Column("weight", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("updated_by_user_id", sa.BigInteger(), nullable=True),
        sa.CheckConstraint(
            "dimension IN ('quality', 'price', 'on_time', 'fill_rate', "
            "'lead_time', 'lead_time_stability')",
            name=op.f("ck_scoring_weights_dimension"),
        ),
        sa.CheckConstraint("weight <= 100", name=op.f("ck_scoring_weights_weight_max")),
        sa.CheckConstraint("weight >= 0", name=op.f("ck_scoring_weights_weight_nonneg")),
        sa.ForeignKeyConstraint(
            ["updated_by_user_id"],
            ["users.id"],
            name=op.f("fk_scoring_weights_updated_by_user_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("dimension", name=op.f("pk_scoring_weights")),
    )
    op.execute(
        sa.text(
            "INSERT INTO scoring_weights (dimension, weight) VALUES "
            "('quality', 40.00), "
            "('price', 25.00), "
            "('on_time', 15.00), "
            "('fill_rate', 8.00), "
            "('lead_time', 6.00), "
            "('lead_time_stability', 6.00)"
        )
    )


def downgrade() -> None:
    op.drop_table("scoring_weights")
    op.drop_index(
        op.f("ix_scoring_weight_audit_change_set_id"),
        table_name="scoring_weight_audit",
    )
    op.drop_table("scoring_weight_audit")
