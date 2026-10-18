"""Embedded product/policy knowledge for vector retrieval (pgvector on PostgreSQL)."""

import sqlalchemy as sa
from alembic import op

revision = "0008_knowledge_chunks"
down_revision = "0007_lookup_failures"
branch_labels = None
depends_on = None


class _Vector(sa.types.UserDefinedType):
    cache_ok = True

    def get_col_spec(self, **_kw):
        return "vector"


def upgrade():
    # Unsized vector: rows are filtered by embedding model, so dimensions can differ by model.
    vector = _Vector() if op.get_bind().dialect.name == "postgresql" else sa.Text()
    op.create_table(
        "knowledge_chunks",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("store_id", sa.String(64), sa.ForeignKey("stores.id"), nullable=False),
        sa.Column("source_type", sa.String(20), nullable=False),
        sa.Column("source_id", sa.String(64), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("content", sa.Text, nullable=False),
        sa.Column("embedding_model", sa.String(100), nullable=False),
        sa.Column("dimensions", sa.Integer, nullable=False),
        sa.Column("embedding", vector, nullable=False),
        sa.Column("updated_at", sa.Integer, nullable=False),
        sa.UniqueConstraint(
            "store_id", "source_type", "source_id", "embedding_model", name="uq_knowledge_source"
        ),
        sa.CheckConstraint("source_type IN ('product','policy')", name="ck_knowledge_source_type"),
    )
    op.create_index("ix_knowledge_store_model", "knowledge_chunks", ["store_id", "embedding_model"])


def downgrade():
    op.drop_table("knowledge_chunks")
