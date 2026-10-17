"""Polish unchanged sample policies and version their updated source content."""

import sqlalchemy as sa
from alembic import op

revision = "0005_policy_copy"
down_revision = "0004_store_name"
branch_labels = None
depends_on = None

POLICIES = {
    "delivery": (
        "DEMO POLICY: Deliveries within Pakistan normally take 3-5 working days. "
        "A flat PKR 250 delivery fee applies. Timings are estimates, not guarantees."
    ),
    "cod": (
        "DEMO POLICY: Cash on delivery is available within Pakistan. A purchase requires "
        "the customer's explicit acceptance of the current quote. "
        "Ordering is not enabled in Version 0.0."
    ),
    "exchange": (
        "DEMO POLICY: Request a size exchange within 7 days of delivery. The item must be "
        "unused with tags intact. The seller confirms eligibility and return shipping arrangements."
    ),
    "returns": (
        "DEMO POLICY: Change-of-mind cash refunds are not offered. Contact the seller about "
        "a wrong or defective item within 7 days; the seller reviews the remedy."
    ),
    "care": (
        "DEMO POLICY: Wash cotton garments separately in cold water using mild detergent. "
        "Avoid bleach and dry in shade. Follow the garment label if it differs."
    ),
    "sizes": (
        "DEMO SIZE GUIDE: S chest 38 inches, M chest 40 inches, L chest 42 inches, XL chest "
        "44 inches for demonstration kurtas. Fit varies by product; ask the seller when uncertain."
    ),
}


def upgrade():
    policies = sa.table(
        "policies",
        sa.column("id", sa.String),
        sa.column("store_id", sa.String),
        sa.column("content", sa.Text),
        sa.column("version", sa.Integer),
    )
    for topic, original in POLICIES.items():
        content = original.removeprefix("DEMO POLICY: ").removeprefix("DEMO SIZE GUIDE: ")
        if topic == "cod":
            content = (
                "Cash on delivery is a planned payment option within Pakistan. A purchase "
                "will require explicit acceptance of the current quote. "
                "Checkout is not available yet."
            )
        elif topic == "sizes":
            content = content.replace("demonstration kurtas", "kurtas")
        op.execute(
            policies.update()
            .where(
                policies.c.store_id == "demo-clothing",
                policies.c.id == f"demo-clothing-{topic}",
                policies.c.content == original,
            )
            .values(content=content, version=policies.c.version + 1)
        )


def downgrade():
    # Preserve published policy text and source versions when rolling back application code.
    pass
