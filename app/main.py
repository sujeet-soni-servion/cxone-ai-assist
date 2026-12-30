"""FastAPI application. Run: uvicorn app.main:app --port 8000  (docs at /docs)."""
import asyncio
import hashlib
import json
import logging
import uuid
from collections import defaultdict
from contextlib import asynccontextmanager
from uuid import UUID

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import config, llm, mcp_client, rag, sessions
from .agent import graph
from .redact import redact
from .schemas import (ApprovalRecord, ApprovalRequest, ErrorResponse, HealthResponse, IntakeResponse, RequirementRequest, SearchRequest,
                      SearchResponse, SessionResponse, SolutionResponse, ToolInfo)

log = logging.getLogger("cxone")
ERRORS = {code: {"model": ErrorResponse} for code in (404, 409, 422, 500, 503)}

@asynccontextmanager
async def lifespan(_: FastAPI):
    try:
        await mcp_client.list_tools()  # start the MCP server before the first request
    except mcp_client.MCPUnavailable as e:
        log.warning("%s", e)
    yield
    await mcp_client.close()


app = FastAPI(
    lifespan=lifespan,
    title="CXone Implementation Assistant API",
    version="1.0.0",
    description="Requirement intake, RAG retrieval, LangGraph orchestration and MCP tools. "
                "Local training build: no authentication, so keep it bound to localhost.",
    responses=ERRORS,
)
_locks: defaultdict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
# Reject foreign Host headers (DNS rebinding against a localhost service).
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])


def _error(request: Request, status: int, code: str, message: str, details: list | None = None) -> JSONResponse:
    return JSONResponse(status_code=status, content={
        "request_id": getattr(request.state, "request_id", str(uuid.uuid4())),
        "error": {"code": code, "message": message, "details": details or []}})


@app.middleware("http")
async def add_request_id(request: Request, call_next):
    request.state.request_id = str(uuid.uuid4())
    try:
        response = await call_next(request)
    except Exception:  # noqa: BLE001 - last resort, never leak internals
        log.exception("unhandled error %s", request.state.request_id)
        response = _error(request, 500, "internal_error", "Unexpected server error.")
    response.headers["X-Request-ID"] = request.state.request_id
    return response


@app.exception_handler(RequestValidationError)
async def invalid_input(request: Request, exc: RequestValidationError):
    details = [{"field": ".".join(str(p) for p in e["loc"]), "message": e["msg"]} for e in exc.errors()]
    return _error(request, 422, "invalid_input", "The request is invalid.", details)


@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, exc: StarletteHTTPException):
    code = {404: "not_found", 409: "conflict", 405: "method_not_allowed", 503: "unavailable"}.get(exc.status_code, "error")
    return _error(request, exc.status_code, code, str(exc.detail))


def _load_session(session_id: UUID) -> dict:
    session = sessions.get(str(session_id))
    if session is None:
        raise HTTPException(404, "Session not found.")
    return session


def _record(session: dict, user: str, assistant: str) -> None:
    session["history"] += [{"role": "user", "content": user, "at": sessions.now()},
                           {"role": "assistant", "content": assistant, "at": sessions.now()}]
    sessions.save(session)


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse("/docs")


@app.get("/health", response_model=HealthResponse, tags=["system"])
async def health():
    models = await asyncio.to_thread(llm.available_models)
    components = {"chat_model": "ok" if config.chat_model() in models else "unavailable (template drafting)"}
    try:
        kb = await asyncio.to_thread(rag.get_kb)
        components["retrieval"] = f"ok ({kb.mode}, {len(kb.chunks)} chunks)"
    except rag.RetrievalError as e:
        components["retrieval"] = f"unavailable ({e})"
    try:
        components["mcp"] = f"ok ({len(await mcp_client.list_tools())} tools)"
    except mcp_client.MCPUnavailable:
        components["mcp"] = "unavailable"
    healthy = all(v.startswith("ok") for v in components.values())
    return {"status": "ok" if healthy else "degraded", "components": components}


@app.post("/api/v1/requirements", response_model=IntakeResponse, tags=["workflow"],
          summary="Requirement intake: free text to structured requirements")
async def intake(body: RequirementRequest, request: Request):
    session = _load_session(body.session_id) if body.session_id else sessions.new()
    async with _locks[session["session_id"]]:
        session = sessions.get(session["session_id"]) or session
        message = redact(body.message)
        state = await graph.analyze({"message": message, "previous": session["requirements"]})
        req = state["requirements"]
        last = session.get("last_solution")
        if last and req != session["requirements"] and last["approval_status"] != "not_applicable":
            last["approval_status"] = "superseded"
        session["requirements"] = req
        _record(session, message, f"Captured capabilities: {', '.join(req['capabilities']) or 'none'}")
    status = "needs_clarification" if not req["capabilities"] else "degraded" if state.get("degraded") else "ok"
    return {"request_id": request.state.request_id, "session_id": session["session_id"], "status": status,
            "requirements": req, "open_questions": state["open_questions"], "warnings": state.get("warnings", [])}


@app.post("/api/v1/solutions", response_model=SolutionResponse, tags=["workflow"],
          summary="Run the full agent workflow and draft a solution")
async def solutions(body: RequirementRequest, request: Request):
    session = _load_session(body.session_id) if body.session_id else sessions.new()
    async with _locks[session["session_id"]]:
        session = sessions.get(session["session_id"]) or session
        message = redact(body.message)
        state = await graph.run(message, session["requirements"])
        recommendations = state.get("recommendations", [])
        solution_id = hashlib.sha256(json.dumps([state["requirements"], recommendations],
                                                sort_keys=True).encode()).hexdigest()[:16]
        response = SolutionResponse(
            request_id=request.state.request_id,
            session_id=session["session_id"],
            status=state["status"],
            requirements=state["requirements"],
            recommendations=recommendations,
            solution_id=solution_id if recommendations else "",
            validation=state.get("validation"),
            approval_status="pending" if recommendations else "not_applicable",
            references=state.get("references", []),
            checklists=state.get("checklists", []),
            open_questions=state.get("open_questions", []),
            warnings=state.get("warnings", []),
            mode={"llm": state.get("llm_used", False), "retrieval": state.get("retrieval_mode", "none")},
            trace=state["trace"],
        )
        session["requirements"] = state["requirements"]
        session["last_solution"] = response.model_dump(mode="json")
        _record(session, message,
                f"{response.status}: {len(response.recommendations)} recommendation(s)")
    return response


@app.post("/api/v1/sessions/{session_id}/approval", response_model=ApprovalRecord, tags=["workflow"],
          summary="Human approval or rejection of the latest draft")
async def approval(session_id: UUID, body: ApprovalRequest):
    async with _locks[str(session_id)]:
        session = _load_session(session_id)
        last = session.get("last_solution")
        if not last or last["approval_status"] == "not_applicable":
            raise HTTPException(409, "There is no draft to approve.")
        if body.solution_id != last["solution_id"] or last["approval_status"] == "superseded":
            raise HTTPException(409, "The draft has changed. Review the latest version.")
        if last["approval_status"] != "pending":
            raise HTTPException(409, f"The draft is already {last['approval_status']}.")
        if body.decision == "approve":
            if not last["validation"]["passed"]:
                raise HTTPException(409, "A draft that failed validation cannot be approved.")
            if any(r["needs_review"] for r in last["recommendations"]) and not body.comment:
                raise HTTPException(409, "Some items need manual review: add a comment saying how they are handled.")
        elif not body.comment:
            raise HTTPException(409, "Give a reason when rejecting.")
        record = {**body.model_dump(), "comment": redact(body.comment), "at": sessions.now()}
        last["approval_status"] = "approved" if body.decision == "approve" else "rejected"
        session.setdefault("approvals", []).append(record)
        sessions.save(session)
    return record


@app.get("/api/v1/sessions/{session_id}", response_model=SessionResponse, tags=["sessions"])
def get_session(session_id: UUID):
    return _load_session(session_id)


@app.delete("/api/v1/sessions/{session_id}", status_code=204, tags=["sessions"])
def delete_session(session_id: UUID):
    if not sessions.delete(str(session_id)):
        raise HTTPException(404, "Session not found.")
    _locks.pop(str(session_id), None)


@app.post("/api/v1/knowledge/search", response_model=SearchResponse, tags=["knowledge"])
def search(body: SearchRequest):
    try:
        kb = rag.get_kb()
    except rag.RetrievalError as e:
        raise HTTPException(503, f"Knowledge base unavailable: {e}") from e
    hits = kb.search(body.query, k=body.top_k)
    return {"mode": kb.mode, "results": [
        {"ref_id": h["ref_id"], "source": h["source"], "section": h["section"],
         "snippet": " ".join(h["text"].split())[:240], "score": h["score"]} for h in hits]}


@app.get("/api/v1/tools", response_model=list[ToolInfo], tags=["knowledge"],
         summary="Tools exposed by the MCP server")
async def tools():
    try:
        return await mcp_client.list_tools()
    except mcp_client.MCPUnavailable as e:
        raise HTTPException(503, str(e)) from e
