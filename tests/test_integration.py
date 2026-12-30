"""End-to-end tests: HTTP -> FastAPI -> LangGraph -> RAG + real MCP subprocess -> response."""
import uuid

import pytest

from app import llm, mcp_client, rag

VOICE = ("We need inbound voice with IVR, Salesforce screen pop and queued callback "
         "for 120 agents, PCI compliant.")


def solve(client, message, session_id=None):
    body = {"message": message} | ({"session_id": session_id} if session_id else {})
    r = client.post("/api/v1/solutions", json=body)
    assert r.status_code == 200, r.text
    return r.json()


# --- happy path -------------------------------------------------------------
def test_requirement_to_solution(client):
    out = solve(client, VOICE)
    req = out["requirements"]
    assert {"voice", "ivr", "crm", "callback", "compliance"} <= set(req["capabilities"])
    assert req["integrations"] == ["Salesforce"] and req["agent_count"] == 120
    assert out["mode"] == {"llm": False, "retrieval": "keyword"}
    ref_ids = {r["ref_id"] for r in out["references"]}
    for rec in out["recommendations"]:
        assert rec["steps"] and rec["citations"] and set(rec["citations"]) <= ref_ids
    assert {"discovery", "voice", "integration", "security-compliance", "go-live"} == \
        {c["topic"] for c in out["checklists"]}
    assert all(c["items"] and not c["items"][0].startswith("{") for c in out["checklists"])
    assert [t.split(":")[0].split(" ")[0] for t in out["trace"]] == \
        ["analyze", "retrieve", "checklists", "draft", "validate", "finalize"]


def test_intake_returns_structured_requirements(client):
    r = client.post("/api/v1/requirements", json={"message": "Web chat and email for 40 agents under GDPR."})
    body = r.json()
    assert r.status_code == 200 and body["requirements"]["channels"] == ["chat", "email"]
    assert body["requirements"]["compliance"] == ["GDPR"] and body["requirements"]["agent_count"] == 40


# --- sessions ---------------------------------------------------------------
def test_session_keeps_context_across_requests(client):
    first = solve(client, VOICE)
    sid = first["session_id"]
    second = solve(client, "Also add email.", sid)
    assert second["session_id"] == sid
    assert {"voice", "crm", "email"} <= set(second["requirements"]["capabilities"])
    assert second["requirements"]["agent_count"] == 120
    saved = client.get(f"/api/v1/sessions/{sid}").json()
    assert [t["role"] for t in saved["history"]] == ["user", "assistant"] * 2
    assert saved["last_solution"]["request_id"] == second["request_id"]


def test_sessions_are_isolated_and_deletable(client):
    a = solve(client, VOICE)["session_id"]
    b = solve(client, "We need workforce management forecasting.")
    assert b["requirements"]["capabilities"] == ["wfm"]
    assert client.delete(f"/api/v1/sessions/{a}").status_code == 204
    assert client.get(f"/api/v1/sessions/{a}").status_code == 404


# --- conditional routing ----------------------------------------------------
def test_vague_requirement_asks_for_clarification(client):
    out = solve(client, "Please help us get better.")
    assert out["status"] == "needs_clarification" and out["open_questions"]
    assert out["recommendations"] == [] and "clarify" in out["trace"][-1]


def test_undocumented_capability_is_flagged_after_second_retrieval(client):
    out = solve(client, "We need outbound campaigns.")
    rec = out["recommendations"][0]
    assert rec["needs_review"] and rec["confidence"] == "low" and rec["citations"] == []
    assert sum(t.startswith("retrieve") for t in out["trace"]) == 2
    assert any("Outbound" in q for q in out["open_questions"])


def test_summary_comes_from_first_meaningful_turn(client):
    sid = solve(client, "Please help us get better.")["session_id"]
    out = solve(client, "We want skills-based routing.", sid)
    assert out["requirements"]["summary"] == "We want skills-based routing."


# --- invalid input ----------------------------------------------------------
@pytest.mark.parametrize("body", [{}, {"message": "   "}, {"message": "x" * 4001},
                                  {"message": "need voice", "session_id": "nope"},
                                  {"message": "need voice", "extra": 1}])
def test_invalid_input_returns_error_envelope(client, body):
    r = client.post("/api/v1/solutions", json=body)
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "invalid_input" and r.json()["request_id"]


def test_unknown_session_and_route(client):
    r = client.post("/api/v1/solutions", json={"message": "need voice", "session_id": str(uuid.uuid4())})
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"
    assert client.get("/nope").json()["error"]["code"] == "not_found"


# --- failures and fallbacks -------------------------------------------------
def test_mcp_unavailable(client, monkeypatch):
    monkeypatch.setenv("MCP_SERVER_PATH", "does/not/exist.py")
    out = solve(client, VOICE)
    assert out["status"] == "degraded" and out["checklists"] == [] and out["recommendations"][0]["citations"]
    assert client.get("/api/v1/tools").status_code == 503
    assert client.get("/health").json()["components"]["mcp"] == "unavailable"


def test_rag_failure_falls_back_to_mcp_search(client, monkeypatch):
    def broken():
        raise rag.RetrievalError("index corrupt")

    monkeypatch.setattr(rag, "get_kb", broken)
    out = solve(client, VOICE)
    assert out["status"] == "degraded" and out["mode"]["retrieval"] == "mcp"
    assert any(r["ref_id"].endswith("#mcp") for r in out["references"]) and out["checklists"]
    assert client.post("/api/v1/knowledge/search", json={"query": "callback"}).status_code == 503


def test_retrieval_and_mcp_both_down(client, monkeypatch, tmp_path):
    monkeypatch.setenv("KNOWLEDGE_DIR", str(tmp_path / "missing"))
    monkeypatch.setenv("MCP_SERVER_PATH", "does/not/exist.py")
    out = solve(client, VOICE)
    assert out["status"] == "degraded" and out["mode"]["retrieval"] == "none"
    assert all(r["needs_review"] for r in out["recommendations"])


def test_unexpected_error_is_not_leaked(monkeypatch):
    from fastapi.testclient import TestClient

    from app.agent import graph
    from app.main import app

    async def boom(*a, **k):
        raise RuntimeError("secret internal detail")

    monkeypatch.setattr(graph, "run", boom)
    with TestClient(app, raise_server_exceptions=False) as c:
        r = c.post("/api/v1/solutions", json={"message": VOICE})
    assert r.status_code == 500 and r.json()["error"]["code"] == "internal_error"
    assert "secret" not in r.text


# --- LLM and vector paths (model stubbed: no Ollama needed) -----------------
@pytest.fixture
def fake_ollama(monkeypatch):
    def embed(texts):
        words = ["voice", "ivr", "crm", "callback", "pci", "email"]
        return [[t.lower().count(w) + 0.01 for w in words] for t in texts]

    monkeypatch.setenv("MAX_DISTANCE", "2")
    monkeypatch.setattr(llm, "available_models", lambda: {"llama3.2", "nomic-embed-text"})
    monkeypatch.setattr(llm, "embed", embed)


def test_llm_and_vector_path(client, fake_ollama, monkeypatch):
    def chat(system, user):
        if "analyse" in system:
            return {"summary": "Voice project", "capabilities": ["reporting", "made-up"]}
        return {"recommendations": [{"capability": "voice", "summary": "LLM-written voice advice."},
                                    {"capability": "made-up", "summary": "ignored"}]}

    monkeypatch.setattr(llm, "chat_json", chat)
    out = solve(client, VOICE)
    assert out["status"] == "ok" and out["mode"] == {"llm": True, "retrieval": "vector"}
    assert "reporting" in out["requirements"]["capabilities"]
    assert "made-up" not in out["requirements"]["capabilities"]
    by_cap = {r["capability"]: r for r in out["recommendations"]}
    assert by_cap["voice"]["summary"] == "LLM-written voice advice."


def test_llm_errors_fall_back(client, fake_ollama, monkeypatch):
    def chat(system, user):
        raise llm.LLMError("timeout")

    monkeypatch.setattr(llm, "chat_json", chat)
    out = solve(client, VOICE)
    assert out["status"] == "degraded" and out["recommendations"][0]["steps"]
    assert any("LLM analysis failed" in w for w in out["warnings"])


# --- MCP contract -----------------------------------------------------------
def test_mcp_tools_discovery_and_validation(client):
    assert {t["name"] for t in client.get("/api/v1/tools").json()} == {"search_documents", "get_checklist"}
    import asyncio
    ok, bad = asyncio.run(mcp_client.call_tools([("search_documents", {"query": "callback"}),
                                                 ("get_checklist", {"topic": "nope"})]))
    assert ok[0] and "callback.md" in ok[1]
    assert not bad[0] and "Unknown topic" in bad[1]


# --- validation and human approval ------------------------------------------
def approve(client, out, **kw):
    body = {"solution_id": out["solution_id"], "decision": "approve", "reviewer": "Lead consultant"} | kw
    return client.post(f"/api/v1/sessions/{out['session_id']}/approval", json=body)


def test_draft_is_validated_then_approved_once(client):
    out = solve(client, VOICE)
    assert out["validation"]["passed"] and out["approval_status"] == "pending"
    assert approve(client, out).status_code == 200
    saved = client.get(f"/api/v1/sessions/{out['session_id']}").json()
    assert saved["last_solution"]["approval_status"] == "approved"
    assert saved["approvals"][0]["reviewer"] == "Lead consultant"
    again = approve(client, out)
    assert again.status_code == 409 and again.json()["error"]["code"] == "conflict"


def test_approval_rules(client):
    out = solve(client, "We need outbound campaigns.")
    assert approve(client, out).status_code == 409                       # gap needs a comment
    assert approve(client, out, decision="reject").status_code == 409    # reason required
    assert approve(client, out, comment="Designed separately").status_code == 200


def test_stale_draft_cannot_be_approved(client):
    out = solve(client, VOICE)
    client.post("/api/v1/requirements", json={"message": "Also add email.", "session_id": out["session_id"]})
    assert approve(client, out).status_code == 409
    newer = solve(client, "Also add reporting.", out["session_id"])
    assert approve(client, out).status_code == 409 and approve(client, newer).status_code == 200


def test_nothing_to_approve(client):
    out = solve(client, "Please help us get better.")
    assert approve(client, out | {"solution_id": "x"}).status_code == 409


def test_invented_figure_is_caught_and_revised(client, fake_ollama, monkeypatch):
    def chat(system, user):
        if "analyse" in system:
            return {"capabilities": []}
        return {"recommendations": [{"capability": "voice", "summary": "This cuts handle time by 37 percent."}]}

    monkeypatch.setattr(llm, "chat_json", chat)
    out = solve(client, VOICE)
    assert out["validation"]["passed"] and any(t.startswith("revise") for t in out["trace"])
    assert "37" not in out["recommendations"][0]["summary"] and out["status"] == "degraded"


# --- security ----------------------------------------------------------------
def test_sensitive_data_is_masked_before_storage(client):
    out = solve(client, "Voice support; contact jane.doe@example.com, test card 4111 1111 1111 1111.")
    saved = client.get(f"/api/v1/sessions/{out['session_id']}").text
    assert "jane.doe" not in saved and "4111" not in saved and "[card]" in saved


def test_foreign_host_is_rejected(client):
    assert client.get("/health", headers={"host": "evil.example"}).status_code == 400


def test_ollama_probe_is_cached(monkeypatch):
    import requests

    calls = []

    def refuse(*a, **k):
        calls.append(1)
        raise requests.ConnectionError()

    monkeypatch.setenv("USE_LLM", "auto")
    monkeypatch.setattr(llm, "_probe", None)
    monkeypatch.setattr(llm.requests, "get", refuse)
    assert llm.available_models() == set() == llm.available_models() and len(calls) == 1


def test_mcp_session_is_reused_and_recovers_from_a_crash(monkeypatch):
    import asyncio
    import os
    import signal

    from mcp.client import stdio

    pids = []
    real = stdio._create_platform_compatible_process

    async def spy(*args, **kwargs):
        process = await real(*args, **kwargs)
        pids.append(process.pid)
        return process

    monkeypatch.setattr(stdio, "_create_platform_compatible_process", spy)

    async def scenario():
        await mcp_client.close()
        call = [("get_checklist", {"topic": "voice"})]
        for _ in range(3):
            assert (await mcp_client.call_tools(call))[0][0]
        assert len(pids) == 1, "one server process for several calls"
        os.kill(pids[0], signal.SIGTERM)
        await asyncio.sleep(1)
        assert (await mcp_client.call_tools(call))[0][0], "reconnects after the server dies"
        assert len(pids) == 2
        await mcp_client.close()

    asyncio.run(scenario())


def test_model_cannot_restore_a_ruled_out_capability(client, fake_ollama, monkeypatch):
    def chat(system, user):
        return {"capabilities": ["chat", "reporting"]} if "analyse" in system else {"recommendations": []}

    monkeypatch.setattr(llm, "chat_json", chat)
    out = solve(client, "Phone support, but no web chat.")
    assert set(out["requirements"]["capabilities"]) == {"voice", "reporting"}


def test_model_returning_the_whole_list_is_ignored(client, fake_ollama, monkeypatch):
    from app.agent.analysis import CAPABILITIES

    def chat(system, user):
        return {"capabilities": list(CAPABILITIES)} if "analyse" in system else {"recommendations": []}

    monkeypatch.setattr(llm, "chat_json", chat)
    assert solve(client, "Phone support only.")["requirements"]["capabilities"] == ["voice"]
