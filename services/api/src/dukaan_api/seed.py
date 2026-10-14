import argparse
import json
from pathlib import Path
from typing import Annotated

from pydantic import Field, StringConstraints
from sqlalchemy.orm import Session

from dukaan_api.config import Settings
from dukaan_api.db import make_engine
from dukaan_api.models import Policy, Product, Store, Variant
from dukaan_api.schemas import Category, Description, InputModel, Money, Name, Sku, Stock

Identifier = Annotated[str, StringConstraints(pattern=r"^[a-z0-9-]{1,40}$")]


class SeedProduct(InputModel):
    id: Identifier
    title: Name
    description: Description
    category: Category
    sku_prefix: Sku
    unit_price_minor: Money
    stock: Stock
    sizes: list[Annotated[str, StringConstraints(pattern=r"^[A-Z0-9]{1,4}$")]] = Field(
        min_length=1, max_length=5
    )
    colors: list[Annotated[str, StringConstraints(pattern=r"^[A-Za-z]{1,12}$")]] = Field(
        min_length=1, max_length=5
    )
    active: bool = True


class SeedStore(InputModel):
    id: Identifier
    name: Name
    products: list[SeedProduct]
    policies: dict[Category, Description]


class SeedCatalog(InputModel):
    version: str
    origin: str
    stores: list[SeedStore] = Field(min_length=1)


def seed(database_url: str, data_dir: Path) -> dict[str, int]:
    catalog = SeedCatalog.model_validate_json(
        (data_dir / "catalog.json").read_text(encoding="utf-8")
    )
    engine = make_engine(database_url)
    counts = {"stores": 0, "products": 0, "variants": 0, "policies": 0}
    try:
        with Session(engine) as db, db.begin():
            for fixture in catalog.stores:
                if db.get(Store, fixture.id) is None:
                    db.add(Store(id=fixture.id, name=fixture.name, currency="PKR"))
                    db.flush()
                    counts["stores"] += 1
                for item in fixture.products:
                    existing = db.get(Product, item.id)
                    if existing is not None:
                        if existing.store_id != fixture.id:
                            raise ValueError(f"Seed product ID belongs to another store: {item.id}")
                        continue
                    product = Product(
                        id=item.id,
                        store_id=fixture.id,
                        title=item.title,
                        description=item.description,
                        category=item.category,
                        active=item.active,
                    )
                    product.variants = [
                        Variant(
                            id=f"{item.id}-{size.lower()}-{color.lower()}",
                            store_id=fixture.id,
                            sku=f"{item.sku_prefix}-{size}-{color.upper()}",
                            size=size,
                            color=color,
                            unit_price_minor=item.unit_price_minor,
                            stock=0
                            if len(item.sizes) > 1 and size == item.sizes[-1]
                            else item.stock,
                        )
                        for size in item.sizes
                        for color in item.colors
                    ]
                    db.add(product)
                    counts["products"] += 1
                    counts["variants"] += len(product.variants)
                for topic, content in fixture.policies.items():
                    policy_id = f"{fixture.id}-{topic}"
                    existing_policy = db.get(Policy, policy_id)
                    if existing_policy is None:
                        db.add(
                            Policy(
                                id=policy_id,
                                store_id=fixture.id,
                                topic=topic,
                                content=content,
                                version=1,
                            )
                        )
                        counts["policies"] += 1
                    elif existing_policy.store_id != fixture.id:
                        raise ValueError(f"Seed policy ID belongs to another store: {policy_id}")
    finally:
        engine.dispose()
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description="Insert missing fictional demo records; no reset.")
    parser.add_argument("--data-dir", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(seed(Settings().database_url, args.data_dir), sort_keys=True))


if __name__ == "__main__":
    main()
