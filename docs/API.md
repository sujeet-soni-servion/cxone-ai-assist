# API and UI contract

Base URL `http://127.0.0.1:8000`. Interactive docs at `/docs`; full schemas in [openapi.json](openapi.json), generated from `app/schemas.py`.

| Method and path | Purpose | Success |
|---|---|---|
| `GET /health` | State of the model, retrieval and MCP | 200 |
| `POST /api/v1/requirements` | Free text to structured requirements | 200 `IntakeResponse` |
| `POST /api/v1/solutions` | Full workflow and draft solution | 200 `SolutionResponse` |
| `POST /api/v1/sessions/{id}/approval` | Approve or reject the latest draft | 200 `ApprovalRecord` |
| `GET /api/v1/sessions/{id}` | Requirements, history, last solution | 200 `SessionResponse` |
| `DELETE /api/v1/sessions/{id}` | Remove a session | 204 |
| `POST /api/v1/knowledge/search` | Search the knowledge base | 200 `SearchResponse` |
| `GET /api/v1/tools` | MCP tools and input schemas | 200 `ToolInfo[]` |

## Request (`requirements` and `solutions`)

```json
{"message": "We need inbound voice with IVR for 120 agents.", "session_id": null}
```

- `message`: 3 to 4000 characters after trimming.
- `session_id`: omit on the first call, then send the returned value.
- Unknown fields are rejected.

## Solution response

| Field | Meaning for the UI |
|---|---|
| `status` | `ok`, `degraded` (show `warnings`) or `needs_clarification` (show `open_questions`) |
| `session_id` | Send with the next message |
| `requirements` | Capabilities, channels, integrations, compliance, agent count, constraints |
| `recommendations[]` | `capability`, `title`, `summary`, `steps`, `risks`, `citations`, `confidence`, `needs_review` |
| `references[]` | `ref_id`, `source`, `section`, `snippet`, `score`; `citations` point here |
| `checklists[]` | `topic`, `items` (from MCP) |
| `open_questions[]` | Ask the user |
| `warnings[]` | What fell back and why |
| `mode` | `llm` and `retrieval` (`vector`, `keyword`, `mcp`, `none`) |
| `trace[]` | Workflow steps taken |
| `notice` | Human review reminder; always display |

`score` is comparable only within one retrieval mode.

## Approval

```json
{"solution_id": "from the solution response", "decision": "approve", "reviewer": "Lead consultant", "comment": ""}
```

A comment is required to reject, or to approve a draft with items marked `needs_review`. Show `validation.findings` to the approver. `approval_status` is `pending`, `approved`, `rejected`, `superseded` or `not_applicable`. Emails and card numbers in messages are replaced with `[email]` and `[card]`.

## Errors

```json
{"request_id": "…", "error": {"code": "invalid_input", "message": "The request is invalid.",
  "details": [{"field": "body.message", "message": "String should have at least 3 characters"}]}}
```

| HTTP | `code` | When |
|---|---|---|
| 404 | `not_found` | Unknown session or route |
| 405 | `method_not_allowed` | Wrong method |
| 409 | `conflict` | Approval rule not met or draft has changed |
| 422 | `invalid_input` | Schema validation failed |
| 500 | `internal_error` | Unexpected failure; details are logged, not returned |
| 503 | `unavailable` | Knowledge base or MCP server unavailable |

API responses carry `X-Request-ID`. A request with a foreign `Host` header is refused with a plain 400 before it reaches the API.
