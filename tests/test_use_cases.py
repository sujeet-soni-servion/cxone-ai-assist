"""Runs every case in data/use_cases.json through the API."""
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app

CASES = json.loads((Path(__file__).parent / "data" / "use_cases.json").read_text(encoding="utf-8"))["cases"]


@pytest.mark.parametrize("case", CASES, ids=[f"{c['id']}-{c['name']}" for c in CASES])
def test_use_case(case):
    r = TestClient(app).post("/api/v1/solutions", json={"message": case["message"]})
    assert r.status_code == 200, r.text
    out = r.json()
    req = out["requirements"]
    assert set(req["capabilities"]) == set(case["expected_capabilities"])
    outcome = "needs_clarification" if out["status"] == "needs_clarification" else "draft"
    assert outcome == case["expected_outcome"]
    assert {x["capability"] for x in out["recommendations"] if x["needs_review"]} == set(case["expected_gaps"])
    cited = {c.split("#")[0] for x in out["recommendations"] for c in x["citations"]}
    assert cited == set(case["expected_documents"])
    for field in ("integrations", "compliance", "agent_count"):
        if f"expected_{field}" in case:
            assert req[field] == case[f"expected_{field}"]
