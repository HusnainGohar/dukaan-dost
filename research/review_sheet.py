"""Blind human review sheet for local assistant smoke runs (engineering, not a benchmark).

build: read smoke_chat.py JSONL outputs, write a shuffled sheet without model names
       plus a separate key, both under ignored research/private.
score: join a graded sheet with its key and print per-model averages.
"""

import argparse
import csv
import json
import random
import statistics
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ROOT / "research" / "private"
FIXED_ACTIONS = {"handover", "orders", "clarify"}
GRADES = ["roman_urdu_1_to_5", "facts_correct_y_n", "unsupported_claim_y_n", "notes"]
SHEET = ["item", "case_id", "query", "expected", "reply", "fixed_text", *GRADES]
KEY = ["item", "model", "run_file", "routing_match", "seconds", "error_code"]


def private(path: Path, parser: argparse.ArgumentParser) -> Path:
    resolved = path.resolve()
    if not resolved.is_relative_to(PRIVATE):
        parser.error(f"{path} must be under ignored research/private")
    return resolved


def load(paths: list[Path]) -> tuple[list[dict], dict[str, dict]]:
    items, runs = [], {}
    for path in paths:
        with path.open(encoding="utf-8") as handle:
            records = [json.loads(line) for line in handle if line.strip()]
        run = next(r for r in records if r["type"] == "run")
        runs[path.name] = run
        for record in records:
            if record["type"] == "case":
                items.append({"record": record, "model": run["model"], "file": path.name})
    return items, runs


def build(inputs: list[Path], sheet: Path, key: Path, seed: int) -> int:
    items, runs = load(inputs)
    random.Random(seed).shuffle(items)
    # Group by case so reviewers compare the same question side by side.
    items.sort(key=lambda item: item["record"]["case"]["id"])
    with sheet.open("x", newline="", encoding="utf-8") as s, key.open("x", newline="") as k:
        sheet_writer, key_writer = csv.writer(s), csv.writer(k)
        sheet_writer.writerow(SHEET)
        key_writer.writerow(KEY)
        for number, item in enumerate(items, 1):
            record, case = item["record"], item["record"]["case"]
            plan = record.get("plan") or {}
            label = f"R{number:03}"
            sheet_writer.writerow(
                [
                    label,
                    case["id"],
                    case["query"],
                    case["review"],
                    record.get("reply") or f"[no reply: {record.get('error_code')}]",
                    "yes" if plan.get("action") in FIXED_ACTIONS else "no",
                    *[""] * len(GRADES),
                ]
            )
            key_writer.writerow(
                [
                    label,
                    item["model"],
                    item["file"],
                    record["routing_match"],
                    record["seconds"],
                    record.get("error_code") or "",
                ]
            )
    print(f"{len(items)} items from {len(runs)} runs; sheet {sheet.name}, key {key.name}")
    return 0


def score(sheet: Path, key: Path) -> int:
    with key.open(newline="") as handle:
        keys = {row["item"]: row for row in csv.DictReader(handle)}
    by_model: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(list))
    with sheet.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            info = keys[row["item"]]
            stats = by_model[info["model"]]
            stats["routing"].append(info["routing_match"] == "True")
            stats["seconds"].append(float(info["seconds"]))
            if row["fixed_text"] == "yes":
                continue
            if row["roman_urdu_1_to_5"].strip():
                stats["roman_urdu"].append(int(row["roman_urdu_1_to_5"]))
            for column, name in [
                ("facts_correct_y_n", "facts"),
                ("unsupported_claim_y_n", "claim"),
            ]:
                value = row[column].strip().lower()
                if value in {"y", "n"}:
                    stats[name].append(value == "y")

    def rate(values: list[bool]) -> str:
        return f"{sum(values)}/{len(values)}" if values else "ungraded"

    for model, stats in sorted(by_model.items()):
        urdu = stats["roman_urdu"]
        language = f"{statistics.mean(urdu):.2f} (n={len(urdu)})" if urdu else "ungraded"
        print(
            f"{model}: routing {rate(stats['routing'])} | "
            f"median {statistics.median(stats['seconds']):.1f}s | "
            f"Roman Urdu {language} | facts correct {rate(stats['facts'])} | "
            f"unsupported claims {rate(stats['claim'])}"
        )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    make = commands.add_parser("build")
    make.add_argument("--inputs", type=Path, nargs="+", required=True)
    make.add_argument("--sheet", type=Path, required=True)
    make.add_argument("--key", type=Path, required=True)
    make.add_argument("--seed", type=int, default=17)
    grade = commands.add_parser("score")
    grade.add_argument("--sheet", type=Path, required=True)
    grade.add_argument("--key", type=Path, required=True)
    args = parser.parse_args(argv)
    sheet, key = private(args.sheet, parser), private(args.key, parser)
    if args.command == "build":
        inputs = [private(path, parser) for path in args.inputs]
        return build(inputs, sheet, key, args.seed)
    return score(sheet, key)


if __name__ == "__main__":
    sys.exit(main())
