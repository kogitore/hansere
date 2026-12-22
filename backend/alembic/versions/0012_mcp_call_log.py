from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0012"
down_revision: str | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '5s'")
    op.create_table(
        "mcp_call_log",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("api_token_id", sa.BigInteger(), nullable=True),
        sa.Column("guest_session_id", sa.BigInteger(), nullable=True),
        sa.Column("user_id", sa.BigInteger(), nullable=True),
        sa.Column("role", sa.String(length=32), nullable=True),
        sa.Column("tenant", sa.String(length=64), nullable=False),
        sa.Column("supplier_id", sa.BigInteger(), nullable=True),
        sa.Column("tool", sa.String(length=80), nullable=False),
        sa.Column("access", sa.String(length=16), nullable=False),
        sa.Column("outcome", sa.String(length=80), nullable=False),
        sa.Column("request_id", sa.String(length=80), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "api_token_id IS NULL OR guest_session_id IS NULL",
            name=op.f("ck_mcp_call_log_one_identity"),
        ),
        sa.CheckConstraint("access IN ('read', 'write')", name=op.f("ck_mcp_call_log_access")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_mcp_call_log")),
    )


def downgrade() -> None:
    op.drop_table("mcp_call_log")
