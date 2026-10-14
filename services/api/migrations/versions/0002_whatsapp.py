"""Durable text intake, delivery events and singleton worker lease."""

import sqlalchemy as sa
from alembic import op

revision = "0002_whatsapp"
down_revision = "0001_foundation"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("messages") as batch:
        batch.add_column(sa.Column("reply_to_message_id", sa.String(64), nullable=True))
        batch.create_foreign_key("fk_message_reply_to", "messages", ["reply_to_message_id"], ["id"])
    op.create_table(
        "whatsapp_jobs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("store_id", sa.String(64), nullable=False),
        sa.Column("conversation_id", sa.String(64), nullable=False),
        sa.Column(
            "inbound_message_id",
            sa.String(64),
            sa.ForeignKey("messages.id"),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "outbound_message_id",
            sa.String(64),
            sa.ForeignKey("messages.id"),
            nullable=True,
            unique=True,
        ),
        sa.Column("phone_number_id", sa.String(32), nullable=False),
        sa.Column("state", sa.String(20), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("available_at", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.Integer(), nullable=False),
        sa.Column("error_code", sa.String(80), nullable=True),
        sa.Column("evidence_json", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(
            ["store_id", "conversation_id"],
            ["conversations.store_id", "conversations.id"],
            name="fk_job_store_conversation",
        ),
        sa.CheckConstraint(
            "state IN ('pending','processing','ready','sending','accepted','failed',"
            "'uncertain','cancelled','blocked')",
            name="ck_whatsapp_job_state",
        ),
        sa.CheckConstraint("attempts >= 0", name="ck_whatsapp_job_attempts"),
    )
    op.create_index("ix_whatsapp_jobs_store_id", "whatsapp_jobs", ["store_id"])
    op.create_index("ix_whatsapp_jobs_conversation_id", "whatsapp_jobs", ["conversation_id"])
    op.create_table(
        "delivery_events",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("store_id", sa.String(64), sa.ForeignKey("stores.id"), nullable=False),
        sa.Column("provider_message_id", sa.String(255), nullable=False),
        sa.Column("phone_number_id", sa.String(32), nullable=False),
        sa.Column("recipient", sa.String(32), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("occurred_at", sa.Integer(), nullable=False),
        sa.Column("error_code", sa.String(80), nullable=True),
        sa.UniqueConstraint(
            "store_id",
            "provider_message_id",
            "status",
            "occurred_at",
            name="uq_delivery_event",
        ),
        sa.CheckConstraint(
            "status IN ('sent','delivered','read','failed')", name="ck_delivery_event_status"
        ),
    )
    op.create_index("ix_delivery_events_store_id", "delivery_events", ["store_id"])
    op.create_index(
        "ix_delivery_events_provider_message_id", "delivery_events", ["provider_message_id"]
    )
    op.create_table(
        "worker_leases",
        sa.Column("id", sa.String(40), primary_key=True),
        sa.Column("owner", sa.String(64), nullable=False),
        sa.Column("expires_at", sa.Integer(), nullable=False),
    )
    op.bulk_insert(
        sa.table(
            "worker_leases",
            sa.column("id", sa.String),
            sa.column("owner", sa.String),
            sa.column("expires_at", sa.Integer),
        ),
        [{"id": "whatsapp", "owner": "", "expires_at": 0}],
    )


def downgrade():
    op.drop_table("worker_leases")
    op.drop_table("delivery_events")
    op.drop_table("whatsapp_jobs")
    with op.batch_alter_table("messages") as batch:
        batch.drop_constraint("fk_message_reply_to", type_="foreignkey")
        batch.drop_column("reply_to_message_id")
