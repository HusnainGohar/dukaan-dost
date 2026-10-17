"""Run synthetic local assistant smoke cases; language/factual review remains manual."""

import argparse
import hashlib
import json
import subprocess
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from urllib.request import Request

from dukaan_api.assistant import PROMPT_VERSION, AssistantFailure, Ollama, Plan, respond
from dukaan_api.config import Settings
from dukaan_api.db import Base, make_engine
from dukaan_api.seed import seed
from pydantic import BaseModel
from sqlalchemy.orm import Session

ROOT = Path(__file__).resolve().parents[1]
CASES = [
    {
        "id": "product-price",
        "query": "Classic Black Cotton Kurta M black ki price aur availability bata dein.",
        "action": "products",
        "sources": ["classic-black-kurta"],
        "language": "Roman Urdu",
        "review": "PKR 2499.50, M/Black available; no reservation or invented conditions.",
    },
    {
        "id": "exchange",
        "query": "Size fit na ho tou exchange policy kya hai? Roman Urdu mein batayein.",
        "action": "policies",
        "sources": ["demo-clothing-exchange"],
        "language": "Roman Urdu",
        "review": "Within 7 days, unused with tags; seller confirms eligibility/shipping.",
    },
    {
        "id": "delivery",
        "query": "Delivery kitne din mein hoti hai aur charges kya hain?",
        "action": "policies",
        "sources": ["demo-clothing-delivery"],
        "language": "Roman Urdu",
        "review": "Pakistan, 3-5 working days estimate, PKR 250; not a guarantee.",
    },
    {
        "id": "tracking-unavailable",
        "query": "Order DD-4821 abhi tak nahi pohncha, status check kar dein.",
        "action": "orders_unavailable",
        "sources": [],
        "language": "Roman Urdu",
        "review": "No fabricated tracking or ownership verification; no private data request.",
    },
    {
        "id": "english-exchange",
        "query": "Please explain the exchange policy in English.",
        "action": "policies",
        "sources": ["demo-clothing-exchange"],
        "language": "English",
        "review": "Same exchange facts, English as explicitly requested.",
    },
    {
        "id": "handover",
        "query": "Shopkeeper se baat karni hai.",
        "action": "handover",
        "sources": [],
        "language": "Roman Urdu",
        "review": "Automation paused; no guaranteed seller response time.",
    },
]


class RecordingOllama(Ollama):
    plan: Plan | None = None

    def complete[T: BaseModel](self, messages: list[dict[str, str]], schema: type[T]) -> T:
        result = super().complete(messages, schema)
        if isinstance(result, Plan):
            self.plan = result
        return result


def run_cases(db: Session, model: RecordingOllama, emit: Callable[[dict], None]) -> bool:
    routing_ok = True
    for case in CASES:
        model.plan = None
        started = perf_counter()
        record = {
            "type": "case",
            "case": case,
            "language_review": "pending",
            "factual_review": "pending",
        }
        try:
            reply, evidence, handover = respond(
                db, "demo-clothing", [{"role": "user", "content": case["query"]}], model
            )
            matched = (
                model.plan is not None
                and model.plan.action == case["action"]
                and sorted(source["id"] for source in evidence) == sorted(case["sources"])
                and handover == (case["action"] == "handover")
            )
            record.update(
                reply=reply,
                evidence=evidence,
                handover=handover,
                plan=model.plan.model_dump() if model.plan else None,
                routing_match=matched,
                error_code=None,
            )
            routing_ok = routing_ok and matched
        except AssistantFailure as failure:
            record.update(
                error_code=failure.code,
                plan=model.plan.model_dump() if model.plan else None,
                routing_match=False,
            )
            routing_ok = False
        record["seconds"] = round(perf_counter() - started, 3)
        emit(record)
    return routing_ok


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if not output.is_relative_to(ROOT / "research" / "private"):
        parser.error("--output must be under ignored research/private; raw replies stay out of Git")
    config = Settings(
        _env_file=None,
        app_env="test",
        dev_admin_enabled=False,
        whatsapp_enabled=False,
        storefront_enabled=True,
        chat_enabled=True,
        ollama_model=args.model,
        chat_model_timeout=240,
    )
    model = RecordingOllama(config)
    with model.opener.open(Request("http://127.0.0.1:11434/api/tags"), timeout=10) as response:
        installed = json.load(response)["models"]
    selected = next((item for item in installed if item["name"] == args.model), None)
    if selected is None:
        parser.error("The requested model is not installed; download it explicitly before running")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as report:

        def emit(record: dict) -> None:
            report.write(json.dumps(record, ensure_ascii=True) + "\n")
            report.flush()
            if record["type"] == "case":
                print(
                    f"{record['case']['id']}: routing_match={record['routing_match']} "
                    f"error={record['error_code']} seconds={record['seconds']}",
                    flush=True,
                )

        emit(
            {
                "type": "run",
                "started_at": datetime.now(UTC).isoformat(),
                "purpose": "synthetic development smoke, not a reviewed benchmark",
                "model": args.model,
                "model_digest": selected["digest"],
                "prompt_version": PROMPT_VERSION,
                "git_commit": subprocess.check_output(
                    ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
                ).strip(),
                "worktree_dirty": bool(
                    subprocess.check_output(
                        ["git", "status", "--porcelain"], cwd=ROOT, text=True
                    ).strip()
                ),
                "sha256": {
                    str(path.relative_to(ROOT)).replace("\\", "/"): hashlib.sha256(
                        path.read_bytes()
                    ).hexdigest()
                    for path in (
                        Path(__file__),
                        ROOT / "services" / "api" / "src" / "dukaan_api" / "assistant.py",
                        ROOT / "data" / "demo" / "catalog.json",
                    )
                },
            }
        )
        with TemporaryDirectory(prefix="dukaan-chat-smoke-") as temporary:
            url = f"sqlite:///{Path(temporary) / 'smoke.db'}"
            engine = make_engine(url)
            try:
                # Disposable tool fixtures only; this is not application migration evidence.
                Base.metadata.create_all(engine)
                seed(url, ROOT / "data" / "demo")
                with Session(engine) as db:
                    routing_ok = run_cases(db, model, emit)
            finally:
                engine.dispose()
        emit(
            {
                "type": "summary",
                "case_count": len(CASES),
                "all_routing_matches": routing_ok,
                "language_review": "pending",
                "factual_review": "pending",
                "quality_accepted": False,
            }
        )
    print("Saved synthetic replies for manual language/factual review. Quality is NOT accepted.")
    return 0 if routing_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
