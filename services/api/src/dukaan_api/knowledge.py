"""Store knowledge embeddings: sync product/policy text and retrieve chat candidates.

Embedded text never carries price or stock; those are read live after the planner picks.
"""

import hashlib
import json
import math
import time
from typing import Protocol
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener
from uuid import uuid4

from sqlalchemy import cast, literal, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from dukaan_api.assistant import AssistantFailure
from dukaan_api.config import Settings
from dukaan_api.delivery import NoRedirect
from dukaan_api.models import KnowledgeChunk, PgVector, Policy, Product
from dukaan_api.worker import write_lock

QUERY_INSTRUCTION = (
    "Given a shop customer's chat message, retrieve the shop products or shop policies "
    "that answer it"
)
PRODUCT_LIMIT = 5
POLICY_LIMIT = 3


class Embedder(Protocol):
    model: str
    dimensions: int

    def embed(self, texts: list[str]) -> list[list[float]]: ...


class OllamaEmbedder:
    def __init__(self, config: Settings):
        self.model = config.embedding_model
        self.dimensions = config.embedding_dimensions
        self.timeout = config.chat_model_timeout
        self.opener = build_opener(NoRedirect)

    def embed(self, texts: list[str]) -> list[list[float]]:
        request = Request(
            "http://127.0.0.1:11434/api/embed",
            data=json.dumps(
                {"model": self.model, "input": texts, "truncate": True, "keep_alive": "10m"}
            ).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                raw = response.read(64 * 1024 * 1024 + 1)
        except HTTPError as exc:
            exc.close()
            raise AssistantFailure(
                "EMBEDDING_MODEL_NOT_FOUND" if exc.code == 404 else "EMBEDDING_HTTP_ERROR"
            ) from None
        except (URLError, TimeoutError, ConnectionError, OSError):
            raise AssistantFailure("EMBEDDING_UNAVAILABLE") from None
        try:
            vectors = json.loads(raw)["embeddings"]
        except (ValueError, KeyError, TypeError):
            raise AssistantFailure("EMBEDDING_RESPONSE_INVALID") from None
        return checked(vectors, len(texts), self.dimensions)


def checked(vectors: object, count: int, dimensions: int) -> list[list[float]]:
    if not isinstance(vectors, list) or len(vectors) != count:
        raise AssistantFailure("EMBEDDING_RESPONSE_INVALID")
    result = []
    for vector in vectors:
        if (
            not isinstance(vector, list)
            or len(vector) != dimensions
            or not all(isinstance(x, int | float) and math.isfinite(x) for x in vector)
        ):
            raise AssistantFailure("EMBEDDING_RESPONSE_INVALID")
        norm = math.sqrt(sum(x * x for x in vector))
        if norm == 0:
            raise AssistantFailure("EMBEDDING_RESPONSE_INVALID")
        result.append([x / norm for x in vector])
    return result


def product_text(product: Product) -> str:
    sizes = sorted({v.size for v in product.variants})
    colours = sorted({v.color for v in product.variants})
    return (
        f"Product: {product.title}\nCategory: {product.category}\n"
        f"{product.description[:1500]}\nSizes: {', '.join(sizes)}\nColours: {', '.join(colours)}"
    )


def policy_text(policy: Policy) -> str:
    return f"Shop policy: {policy.topic}\n{policy.content[:3000]}"


def sources(db: Session, store_id: str) -> dict[tuple[str, str], str]:
    products = db.scalars(
        select(Product).where(Product.store_id == store_id, Product.active.is_(True)).limit(1001)
    ).all()
    policies = db.scalars(select(Policy).where(Policy.store_id == store_id).limit(101)).all()
    if len(products) > 1000 or len(policies) > 100:
        raise AssistantFailure("CHAT_CATALOG_LIMIT")
    texts = {("product", p.id): product_text(p) for p in products}
    texts.update({("policy", p.topic): policy_text(p) for p in policies})
    return texts


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sync(db: Session, store_id: str, embedder: Embedder) -> int:
    """Bring this store's chunks up to date; returns how many texts were embedded."""
    texts = sources(db, store_id)
    current = {
        (c.source_type, c.source_id): c.content_hash
        for c in db.scalars(
            select(KnowledgeChunk).where(
                KnowledgeChunk.store_id == store_id,
                KnowledgeChunk.embedding_model == embedder.model,
                KnowledgeChunk.dimensions == embedder.dimensions,
            )
        )
    }
    stale = set(current) - set(texts)
    changed = [key for key, text in texts.items() if current.get(key) != digest(text)]
    db.rollback()
    if not stale and not changed:
        return 0
    vectors: list[list[float]] = []
    for start in range(0, len(changed), 32):
        batch = changed[start : start + 32]
        vectors.extend(embedder.embed([texts[key] for key in batch]))
    try:
        write_lock(db)
        rows = {
            (c.source_type, c.source_id): c
            for c in db.scalars(
                select(KnowledgeChunk).where(
                    KnowledgeChunk.store_id == store_id,
                    KnowledgeChunk.embedding_model == embedder.model,
                )
            )
        }
        for key in stale:
            if key in rows:
                db.delete(rows[key])
        now = int(time.time())
        for key, vector in zip(changed, vectors, strict=True):
            row = rows.get(key)
            if row is None:
                row = KnowledgeChunk(
                    id=str(uuid4()),
                    store_id=store_id,
                    source_type=key[0],
                    source_id=key[1],
                    embedding_model=embedder.model,
                )
                db.add(row)
            row.content, row.content_hash = texts[key], digest(texts[key])
            row.dimensions, row.embedding, row.updated_at = embedder.dimensions, vector, now
        db.commit()
    except IntegrityError:
        # A concurrent sync inserted the same source; its rows are equally current.
        db.rollback()
    return len(changed)


def nearest(
    db: Session, store_id: str, embedder: Embedder, vector: list[float], kind: str, limit: int
) -> list[str]:
    scope = (
        KnowledgeChunk.store_id == store_id,
        KnowledgeChunk.source_type == kind,
        KnowledgeChunk.embedding_model == embedder.model,
        KnowledgeChunk.dimensions == embedder.dimensions,
    )
    if db.bind.dialect.name == "postgresql":
        query = cast(literal("[" + ",".join(repr(x) for x in vector) + "]"), PgVector())
        return list(
            db.scalars(
                select(KnowledgeChunk.source_id)
                .where(*scope)
                .order_by(KnowledgeChunk.embedding.op("<=>")(query), KnowledgeChunk.source_id)
                .limit(limit)
            )
        )
    rows = db.execute(select(KnowledgeChunk.source_id, KnowledgeChunk.embedding).where(*scope))
    scored = sorted(
        ((-sum(a * b for a, b in zip(vector, emb, strict=True)), sid) for sid, emb in rows),
    )
    return [sid for _, sid in scored[:limit]]


def query_text(history: list[dict[str, str]]) -> str:
    recent = [m["content"] for m in history if m["role"] == "user"][-2:]
    return f"Instruct: {QUERY_INSTRUCTION}\nQuery: " + "\n".join(recent)[-2000:]


class Retriever:
    """Vector candidates for the planner; the backend still owns IDs, prices and stock."""

    def __init__(self, embedder: Embedder):
        self.embedder = embedder

    def candidates(
        self, db: Session, store_id: str, history: list[dict[str, str]]
    ) -> tuple[list[Product], list[Policy]]:
        sync(db, store_id, self.embedder)
        vector = self.embedder.embed([query_text(history)])[0]
        product_ids = nearest(db, store_id, self.embedder, vector, "product", PRODUCT_LIMIT)
        topics = nearest(db, store_id, self.embedder, vector, "policy", POLICY_LIMIT)
        products = {
            p.id: p
            for p in db.scalars(
                select(Product).where(
                    Product.store_id == store_id,
                    Product.active.is_(True),
                    Product.id.in_(product_ids),
                )
            )
        }
        policies = {
            p.topic: p
            for p in db.scalars(
                select(Policy).where(Policy.store_id == store_id, Policy.topic.in_(topics))
            )
        }
        return (
            [products[i] for i in product_ids if i in products],
            [policies[t] for t in topics if t in policies],
        )
