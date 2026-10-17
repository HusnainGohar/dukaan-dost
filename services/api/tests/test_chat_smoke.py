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
        assert len(records) == len(cases) == 6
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
