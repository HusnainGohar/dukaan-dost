"""Shared failed order-lookup attempts so every API worker enforces one limit."""

import sqlalchemy as sa
from alembic import op

revision = "0007_lookup_failures"
down_revision = "0006_orders"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "lookup_failures",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("key_hash", sa.String(64), nullable=False),
        sa.Column("created_at", sa.Float, nullable=False),
    )
    op.create_index("ix_lookup_failures_key_time", "lookup_failures", ["key_hash", "created_at"])
    op.create_index("ix_lookup_failures_created_at", "lookup_failures", ["created_at"])


def downgrade():
    op.drop_table("lookup_failures")
