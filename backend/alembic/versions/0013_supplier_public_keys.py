from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0013"
down_revision: str | None = "0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_HELD = (
    "confirmed_at IS NOT NULL OR "
    "(status = 'pending' AND revoked_at IS NULL AND pending_expires_at IS NOT NULL)"
)
_ACTIONS = "('upload', 'replace', 'revoke', 'confirm', 'reject', 'encrypt', 'verify', 'decrypt')"
_OUTCOMES = "('success', 'failure')"


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '5s'")
    op.create_table(
        "supplier_public_keys",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("supplier_id", sa.BigInteger(), nullable=False),
        sa.Column("armored_public_key", sa.Text(), nullable=False),
        sa.Column("fingerprint", sa.String(length=40), nullable=False),
        sa.Column("key_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("algorithm", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("created_by", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("confirmed_by", sa.BigInteger(), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("replaces_id", sa.BigInteger(), nullable=True),
        sa.Column("pending_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('pending', 'active', 'retired', 'revoked')",
            name=op.f("ck_supplier_public_keys_status"),
        ),
        sa.CheckConstraint(
            "fingerprint ~ '^[0-9a-f]{40}$'",
            name=op.f("ck_supplier_public_keys_fingerprint"),
        ),
        sa.ForeignKeyConstraint(
            ["supplier_id"],
            ["suppliers.id"],
            name=op.f("fk_supplier_public_keys_supplier_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name=op.f("fk_supplier_public_keys_created_by"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["confirmed_by"],
            ["users.id"],
            name=op.f("fk_supplier_public_keys_confirmed_by"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["replaces_id"],
            ["supplier_public_keys.id"],
            name=op.f("fk_supplier_public_keys_replaces_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_supplier_public_keys")),
    )
    op.create_index(
        op.f("ix_supplier_public_keys_supplier_id"),
        "supplier_public_keys",
        ["supplier_id"],
        unique=False,
    )
    op.create_index(
        "uq_supplier_public_keys_one_active",
        "supplier_public_keys",
        ["supplier_id"],
        unique=True,
        postgresql_where=sa.text("status = 'active'"),
    )
    op.create_index(
        "uq_supplier_public_keys_fingerprint_held",
        "supplier_public_keys",
        ["fingerprint"],
        unique=True,
        postgresql_where=sa.text(_HELD),
    )
    op.create_table(
        "openpgp_audit",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("actor_user_id", sa.BigInteger(), nullable=True),
        sa.Column("supplier_id", sa.BigInteger(), nullable=True),
        sa.Column("action", sa.String(length=16), nullable=False),
        sa.Column("outcome", sa.String(length=16), nullable=False),
        sa.Column("failure_class", sa.String(length=64), nullable=True),
        sa.Column("fingerprint", sa.String(length=40), nullable=True),
        sa.Column("object_kind", sa.String(length=64), nullable=False),
        sa.Column("object_id", sa.BigInteger(), nullable=True),
        sa.CheckConstraint(
            f"action IN {_ACTIONS}",
            name=op.f("ck_openpgp_audit_action"),
        ),
        sa.CheckConstraint(
            f"outcome IN {_OUTCOMES}",
            name=op.f("ck_openpgp_audit_outcome"),
        ),
        sa.CheckConstraint(
            "fingerprint IS NULL OR fingerprint ~ '^[0-9a-f]{40}$'",
            name=op.f("ck_openpgp_audit_fingerprint"),
        ),
        sa.ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            name=op.f("fk_openpgp_audit_actor_user_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["supplier_id"],
            ["suppliers.id"],
            name=op.f("fk_openpgp_audit_supplier_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_openpgp_audit")),
    )


def downgrade() -> None:
    op.drop_table("openpgp_audit")
    op.drop_table("supplier_public_keys")
