"""Store-scoped catalog and conversation foundation."""

import sqlalchemy as sa
from alembic import op

revision = "0001_foundation"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    if op.get_bind().dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.create_table(
        "stores",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.CheckConstraint("currency = 'PKR'", name="ck_store_currency"),
    )
    op.create_table(
        "products",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("store_id", sa.String(64), sa.ForeignKey("stores.id"), nullable=False),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("category", sa.String(60), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.UniqueConstraint("store_id", "id", name="uq_product_store_id"),
    )
    op.create_index("ix_products_store_id", "products", ["store_id"])
    op.create_table(
        "variants",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("store_id", sa.String(64), nullable=False),
        sa.Column("product_id", sa.String(64), nullable=False),
        sa.Column("sku", sa.String(64), nullable=False),
        sa.Column("size", sa.String(20), nullable=False),
        sa.Column("color", sa.String(40), nullable=False),
        sa.Column("unit_price_minor", sa.Integer(), nullable=False),
        sa.Column("stock", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["store_id", "product_id"],
            ["products.store_id", "products.id"],
            name="fk_variant_store_product",
        ),
        sa.UniqueConstraint("store_id", "sku", name="uq_variant_store_sku"),
        sa.CheckConstraint("unit_price_minor >= 0", name="ck_variant_price"),
        sa.CheckConstraint("stock >= 0", name="ck_variant_stock"),
        sa.CheckConstraint("length(sku) > 0", name="ck_variant_sku"),
    )
    op.create_index("ix_variants_store_id", "variants", ["store_id"])
    op.create_index("ix_variants_product_id", "variants", ["product_id"])
    op.create_table(
        "policies",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("store_id", sa.String(64), sa.ForeignKey("stores.id"), nullable=False),
        sa.Column("topic", sa.String(60), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.UniqueConstraint("store_id", "topic", name="uq_policy_store_topic"),
        sa.CheckConstraint("version >= 1", name="ck_policy_version"),
    )
    op.create_index("ix_policies_store_id", "policies", ["store_id"])
    op.create_table(
        "customers",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("store_id", sa.String(64), sa.ForeignKey("stores.id"), nullable=False),
        sa.Column("channel", sa.String(20), nullable=False),
        sa.Column("channel_identity", sa.String(160), nullable=False),
        sa.UniqueConstraint("store_id", "id", name="uq_customer_store_id"),
        sa.UniqueConstraint("store_id", "channel", "channel_identity", name="uq_customer_identity"),
    )
    op.create_index("ix_customers_store_id", "customers", ["store_id"])
    op.create_table(
        "conversations",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("store_id", sa.String(64), nullable=False),
        sa.Column("customer_id", sa.String(64), nullable=False),
        sa.Column("channel", sa.String(20), nullable=False),
        sa.Column("mode", sa.String(20), nullable=False),
        sa.Column("state", sa.String(40), nullable=False),
        sa.ForeignKeyConstraint(
            ["store_id", "customer_id"],
            ["customers.store_id", "customers.id"],
            name="fk_conversation_store_customer",
        ),
        sa.UniqueConstraint("store_id", "id", name="uq_conversation_store_id"),
        sa.CheckConstraint("mode IN ('bot', 'human')", name="ck_conversation_mode"),
    )
    op.create_index("ix_conversations_store_id", "conversations", ["store_id"])
    op.create_table(
        "messages",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("store_id", sa.String(64), nullable=False),
        sa.Column("conversation_id", sa.String(64), nullable=False),
        sa.Column("channel", sa.String(20), nullable=False),
        sa.Column("provider_message_id", sa.String(255), nullable=True),
        sa.Column("direction", sa.String(20), nullable=False),
        sa.Column("message_type", sa.String(20), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column(
            "received_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.ForeignKeyConstraint(
            ["store_id", "conversation_id"],
            ["conversations.store_id", "conversations.id"],
            name="fk_message_store_conversation",
        ),
        sa.UniqueConstraint(
            "store_id", "channel", "provider_message_id", name="uq_provider_message"
        ),
        sa.CheckConstraint("direction IN ('inbound', 'outbound')", name="ck_message_direction"),
    )
    op.create_index("ix_messages_store_id", "messages", ["store_id"])
    op.create_index("ix_messages_conversation_id", "messages", ["conversation_id"])


def downgrade():
    for table in (
        "messages",
        "conversations",
        "customers",
        "policies",
        "variants",
        "products",
        "stores",
    ):
        op.drop_table(table)
    # The database owner manages shared extensions; downgrades do not remove pgvector.
