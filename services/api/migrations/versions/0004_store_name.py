"""Refresh the default sample store name without changing custom store names."""

import sqlalchemy as sa
from alembic import op

revision = "0004_store_name"
down_revision = "0003_web_chat"
branch_labels = None
depends_on = None


def upgrade():
    stores = sa.table("stores", sa.column("id", sa.String), sa.column("name", sa.String))
    op.execute(
        stores.update()
        .where(stores.c.id == "demo-clothing", stores.c.name == "Rang Demo Clothing")
        .values(name="Rang Clothing")
    )


def downgrade():
    # The previous display name is not authoritative; preserve seller naming on rollback.
    pass
