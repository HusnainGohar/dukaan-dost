"""Private anonymous web sessions and idempotent assistant turns."""

import sqlalchemy as sa
from alembic import op

revision = "0003_web_chat"
down_revision = "0002_whatsapp"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "web_sessions",
        sa.Column("token_hash", sa.String(64), primary_key=True),
        sa.Column("store_id", sa.String(64), nullable=False),
        sa.Column("conversation_id", sa.String(64), nullable=False, unique=True),
        sa.Column("expires_at", sa.Integer(), nullable=False),
        sa.Column("busy_until", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["store_id", "conversation_id"],
            ["conversations.store_id", "conversations.id"],
            name="fk_web_session_conversation",
        ),
    )
    op.create_table(
        "web_turns",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("store_id", sa.String(64), nullable=False),
        sa.Column("conversation_id", sa.String(64), nullable=False),
        sa.Column("request_id", sa.String(36), nullable=False),
        sa.Column(
            "inbound_message_id", sa.String(64), sa.ForeignKey("messages.id"), nullable=False
        ),
        sa.Column("state", sa.String(20), nullable=False),
        sa.Column("error_code", sa.String(80), nullable=True),
        sa.Column("evidence_json", sa.Text(), nullable=False),
        sa.Column("model_name", sa.String(100), nullable=False),
        sa.Column("prompt_version", sa.String(60), nullable=False),
        sa.ForeignKeyConstraint(
            ["store_id", "conversation_id"],
            ["conversations.store_id", "conversations.id"],
            name="fk_web_turn_conversation",
        ),
        sa.UniqueConstraint("conversation_id", "request_id", name="uq_web_turn_request"),
        sa.CheckConstraint(
            "state IN ('processing','complete','failed','cancelled')", name="ck_web_turn_state"
        ),
    )
    op.create_index("ix_web_turns_conversation_id", "web_turns", ["conversation_id"])


def downgrade():
    op.drop_table("web_turns")
    op.drop_table("web_sessions")
