import hashlib
import json
import re
import runpy
from urllib.parse import unquote

from conftest import ROOT


def test_research_manifest_matches_validated_fixtures():
    namespace = runpy.run_path(str(ROOT / "research" / "validate.py"))
    actual = namespace["validate"]()
    saved = json.loads((ROOT / "research" / "experiment_manifest.json").read_text())
    assert actual == saved
    assert actual["experiments_run"] is False
    assert actual["results"] is None
    for relative, expected_hash in actual["sha256"].items():
        assert hashlib.sha256((ROOT / relative).read_bytes()).hexdigest() == expected_hash


def test_foundation_workflow_structure_has_no_credentials_or_customer_data():
    workflow = json.loads((ROOT / "workflows" / "n8n" / "foundation-health.json").read_text())
    assert workflow["active"] is False
    assert len(workflow["nodes"]) == 2
    names = {node["name"] for node in workflow["nodes"]}
    assert all("credentials" not in node for node in workflow["nodes"])
    assert "pinData" not in workflow
    for source, branches in workflow["connections"].items():
        assert source in names
        for output in branches["main"]:
            for connection in output:
                assert connection["node"] in names
    health = workflow["nodes"][1]
    assert health["parameters"]["url"] == "http://api:8000/health"
    assert health["parameters"]["options"]["timeout"] == 5000
    assert health["maxTries"] == 3
    assert health["type"] == "n8n-nodes-base.httpRequest"


def test_documentation_relative_links_exist():
    files = [
        ROOT / "README.md",
        ROOT / "AGENTS.md",
        *(ROOT / "docs").rglob("*.md"),
        *(ROOT / "ai").rglob("*.md"),
        *(ROOT / "research").rglob("*.md"),
        *(ROOT / "workflows").rglob("*.md"),
    ]
    broken = []
    for path in files:
        for target in re.findall(r"\[[^]]+\]\(([^)]+)\)", path.read_text(encoding="utf-8")):
            if target.startswith(("https://", "http://", "#")):
                continue
            relative = unquote(target.split("#", 1)[0])
            if not (path.parent / relative).exists():
                broken.append(f"{path.relative_to(ROOT)} -> {relative}")
    assert not broken, "\n".join(broken)
