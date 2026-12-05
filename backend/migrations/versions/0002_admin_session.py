"""Admin sessions (Phase 3 - admin authentication, NFR7).

Server-side sessions for logged-in managers. Only a SHA-256 hash of the session token is
stored; logout deletes the row. See BUILD_PLAN.md Open question 16.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-05 10:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "admin_session",
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("manager_id", sa.Integer(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "last_seen_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["manager_id"],
            ["manager.manager_id"],
            name=op.f("fk_admin_session_manager_id_manager"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("token_hash", name=op.f("pk_admin_session")),
    )
    op.create_index(
        op.f("ix_admin_session_manager_id"), "admin_session", ["manager_id"], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_admin_session_manager_id"), table_name="admin_session")
    op.drop_table("admin_session")
