import csv
import json
import runpy
import sys

import pytest
from conftest import ROOT
from dukaan_api.assistant import Answer, AssistantFailure, Plan
from dukaan_api.db import make_engine
from sqlalchemy.orm import Session

SMOKE = runpy.run_path(str(ROOT / "research" / "smoke_chat.py"))


@pytest.mark.parametrize("outcome", ["match", "wrong-source", "wrong-action", "model-failure"])
def test_smoke_records_every_case_without_claiming_language_acceptance(database_url, outcome):
    cases = SMOKE["CASES"]

    class FixtureModel(SMOKE["RecordingOllama"]):
        def __init__(self):
            self.index = 0

        def complete(self, messages, schema):
            if schema is Answer:
                return Answer(reply="TEST FIXTURE, not actual inference or language evidence.")
            case = cases[self.index]
            self.index += 1
            if outcome == "model-failure":
                raise AssistantFailure("MODEL_UNAVAILABLE")
            action = "clarify" if outcome == "wrong-action" else case["action"]
            topics = [source.removeprefix("demo-clothing-") for source in case["sources"]]
            self.plan = Plan(
                action=action,
                product_ids=case["sources"] if action == "products" else [],
                policy_topics=["care"] if outcome == "wrong-source" else topics,
            )
            return self.plan

    records = []
    engine = make_engine(database_url)
    try:
        with Session(engine) as db:
            passed = SMOKE["run_cases"](db, FixtureModel(), records.append)
        assert passed is (outcome == "match")
        assert len(records) == len(cases) == 9
        assert all(record["language_review"] == "pending" for record in records)
        assert all(record["factual_review"] == "pending" for record in records)
        assert all(record["seconds"] >= 0 for record in records)
        if outcome == "model-failure":
            assert all(record["error_code"] == "MODEL_UNAVAILABLE" for record in records)
        else:
            assert all(record["error_code"] is None for record in records)
    finally:
        engine.dispose()


def test_smoke_refuses_raw_output_outside_ignored_directory(monkeypatch, tmp_path):
    output = tmp_path / "public-replies.jsonl"
    monkeypatch.setattr(
        sys, "argv", ["smoke_chat.py", "--model", "qwen3:1.7b", "--output", str(output)]
    )
    with pytest.raises(SystemExit) as failure:
        SMOKE["main"]()
    assert failure.value.code == 2
    assert not output.exists()


REVIEW = runpy.run_path(str(ROOT / "research" / "review_sheet.py"))


def test_review_sheet_is_blind_private_and_scores_grades(monkeypatch, tmp_path):
    private = tmp_path / "private"
    private.mkdir()
    monkeypatch.setitem(REVIEW["private"].__globals__, "PRIVATE", private)
    inputs = []
    for model, action in [("model-a:1b", "products"), ("model-b:4b", "orders")]:
        path = private / f"{model.replace(':', '-')}.jsonl"
        records = [
            {"type": "run", "model": model},
            {
                "type": "case",
                "case": {"id": "price", "query": "Price?", "review": "PKR 1"},
                "plan": {"action": action},
                "reply": f"jawab {action}",
                "routing_match": action == "products",
                "seconds": 2.0,
                "error_code": None,
            },
        ]
        path.write_text("\n".join(json.dumps(r) for r in records), encoding="utf-8")
        inputs.append(str(path))
    sheet, key = private / "sheet.csv", private / "key.csv"
    build = ["build", "--inputs", *inputs, "--sheet", str(sheet), "--key", str(key)]
    assert REVIEW["main"](build) == 0
    text = sheet.read_text(encoding="utf-8")
    assert "model-a" not in text and "model-b" not in text
    rows = list(csv.DictReader(sheet.open(encoding="utf-8")))
    assert sorted(r["fixed_text"] for r in rows) == ["no", "yes"]
    for row in rows:
        row.update(roman_urdu_1_to_5="4", facts_correct_y_n="y", unsupported_claim_y_n="n")
    with sheet.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    REVIEW["main"](["score", "--sheet", str(sheet), "--key", str(key)])
    with pytest.raises(SystemExit):
        REVIEW["main"](["score", "--sheet", str(tmp_path / "public.csv"), "--key", str(key)])
