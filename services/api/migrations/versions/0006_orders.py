"""Cash-on-delivery orders, accepted line snapshots and seller status history."""

import sqlalchemy as sa
from alembic import op

revision = "0006_orders"
down_revision = "0005_policy_copy"
branch_labels = None
depends_on = None

STATUSES = "status IN ('placed','confirmed','shipped','delivered','cancelled')"
PREVIOUS_COD = (
    "Cash on delivery is a planned payment option within Pakistan. A purchase "
    "will require explicit acceptance of the current quote. "
    "Checkout is not available yet."
)
COD = (
    "Cash on delivery is available within Pakistan. Review your cart, accept the current "
    "quote and pay in cash when your order arrives. The seller confirms each order "
    "before dispatch."
)


def upgrade():
    op.create_table(
        "orders",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("store_id", sa.String(64), sa.ForeignKey("stores.id"), nullable=False),
        sa.Column("order_number", sa.String(20), nullable=False),
        sa.Column("request_id", sa.String(36), nullable=False),
        sa.Column("request_hash", sa.String(64), nullable=False),
        sa.Column("customer_name", sa.String(80), nullable=False),
        sa.Column("phone", sa.String(11), nullable=False),
        sa.Column("address", sa.String(300), nullable=False),
        sa.Column("city", sa.String(60), nullable=False),
        sa.Column("notes", sa.String(300), nullable=False),
        sa.Column("payment_method", sa.String(10), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("subtotal_minor", sa.Integer(), nullable=False),
        sa.Column("delivery_fee_minor", sa.Integer(), nullable=False),
        sa.Column("total_minor", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.Integer(), nullable=False),
        sa.UniqueConstraint("store_id", "id", name="uq_order_store_id"),
        sa.UniqueConstraint("store_id", "order_number", name="uq_order_number"),
        sa.UniqueConstraint("store_id", "request_id", name="uq_order_request"),
        sa.CheckConstraint(STATUSES, name="ck_order_status"),
        sa.CheckConstraint("payment_method = 'cod'", name="ck_order_payment"),
        sa.CheckConstraint(
            "subtotal_minor >= 0 AND delivery_fee_minor >= 0 "
            "AND total_minor = subtotal_minor + delivery_fee_minor",
            name="ck_order_totals",
        ),
    )
    op.create_index("ix_orders_store_id", "orders", ["store_id"])
    op.create_index("ix_orders_created_at", "orders", ["created_at"])
    op.create_table(
        "order_items",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("store_id", sa.String(64), nullable=False),
        sa.Column("order_id", sa.String(64), nullable=False),
        sa.Column("variant_id", sa.String(64), nullable=False),
        sa.Column("product_id", sa.String(64), nullable=False),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("sku", sa.String(64), nullable=False),
        sa.Column("size", sa.String(20), nullable=False),
        sa.Column("color", sa.String(40), nullable=False),
        sa.Column("unit_price_minor", sa.Integer(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("line_total_minor", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["store_id", "order_id"], ["orders.store_id", "orders.id"], name="fk_order_item_order"
        ),
        sa.CheckConstraint("quantity BETWEEN 1 AND 10", name="ck_order_item_quantity"),
        sa.CheckConstraint(
            "unit_price_minor >= 0 AND line_total_minor = unit_price_minor * quantity",
            name="ck_order_item_total",
        ),
    )
    op.create_index("ix_order_items_order_id", "order_items", ["order_id"])
    op.create_table(
        "order_events",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("store_id", sa.String(64), nullable=False),
        sa.Column("order_id", sa.String(64), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("created_at", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["store_id", "order_id"], ["orders.store_id", "orders.id"], name="fk_order_event_order"
        ),
        sa.CheckConstraint(STATUSES, name="ck_order_event_status"),
    )
    op.create_index("ix_order_events_order_id", "order_events", ["order_id"])
    policies = sa.table(
        "policies",
        sa.column("id", sa.String),
        sa.column("store_id", sa.String),
        sa.column("content", sa.Text),
        sa.column("version", sa.Integer),
    )
    # Only the unchanged sample text is upgraded; seller-edited policies are preserved.
    op.execute(
        policies.update()
        .where(
            policies.c.store_id == "demo-clothing",
            policies.c.id == "demo-clothing-cod",
            policies.c.content == PREVIOUS_COD,
        )
        .values(content=COD, version=policies.c.version + 1)
    )


def downgrade():
    # Policy text is preserved, matching 0005; order data is removed with its tables.
    op.drop_table("order_events")
    op.drop_table("order_items")
    op.drop_table("orders")
