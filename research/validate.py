"""Validate draft development fixtures and emit their reproducibility manifest."""

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "data" / "demo" / "catalog.json"
DATASET = ROOT / "research" / "datasets" / "development.json"


def validate() -> dict:
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    dataset = json.loads(DATASET.read_text(encoding="utf-8"))
    if dataset["catalog_version"] != catalog["version"]:
        raise ValueError("Dataset and catalog versions differ")
    if dataset["annotation_status"] != "draft_unreviewed":
        raise ValueError("Record actual review provenance before changing annotation status")
    if dataset["source_origin"] != "synthetic" or dataset["split"] != "development":
        raise ValueError("Initial fixtures must be synthetic development examples")
    products = {item["id"] for store in catalog["stores"] for item in store["products"]}
    documents = {
        f"{store['id']}-{topic}" for store in catalog["stores"] for topic in store["policies"]
    }
    seen = set()
    families = set()
    for case in dataset["cases"]:
        required = ("case_id", "query_family_id", "raw_query", "category", "expected_action")
        if any(not isinstance(case.get(key), str) or not case[key].strip() for key in required):
            raise ValueError("Case is missing required nonempty fields")
        if case["case_id"] in seen:
            raise ValueError(f"Duplicate case ID: {case['case_id']}")
        seen.add(case["case_id"])
        families.add(case["query_family_id"])
        if set(case.get("relevant_product_ids", [])) - products:
            raise ValueError(f"Unknown product reference in {case['case_id']}")
        if set(case.get("relevant_document_ids", [])) - documents:
            raise ValueError(f"Unknown policy reference in {case['case_id']}")
    if not 30 <= len(seen) <= 50:
        raise ValueError("The initial development set must contain 30-50 cases")
    return {
        "catalog_version": catalog["version"],
        "dataset_version": dataset["dataset_version"],
        "annotation_status": dataset["annotation_status"],
        "split": dataset["split"],
        "case_count": len(seen),
        "query_family_count": len(families),
        "sha256": {
            str(path.relative_to(ROOT)).replace("\\", "/"): hashlib.sha256(
                path.read_bytes()
            ).hexdigest()
            for path in (CATALOG, DATASET)
        },
        "conditions": [
            "A_keyword_live",
            "B_vector_raw_live",
            "C_vector_normalized_live",
            "D_vector_normalized_offline_stale_reads",
        ],
        "experiments_run": False,
        "results": None,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write-manifest", type=Path)
    args = parser.parse_args()
    manifest = json.dumps(validate(), indent=2, ensure_ascii=True) + "\n"
    if args.write_manifest:
        args.write_manifest.write_text(manifest, encoding="utf-8")
    print(manifest, end="")


if __name__ == "__main__":
    main()
