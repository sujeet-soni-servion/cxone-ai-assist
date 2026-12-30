# cxone-ai-assist

CXone Implementation Assistant: the capstone build that integrates FastAPI, a RAG pipeline, a LangGraph workflow, MCP tools and a defined UI/API contract.

> The documents in `knowledge/` are **illustrative samples written for this project**. Output is a draft for a consultant to review.

## Run

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
```

Open http://127.0.0.1:8000/docs, then in a second terminal:

```powershell
.venv\Scripts\python.exe demo.py --save docs\DEMO_RESULTS.md
.venv\Scripts\python.exe -m pytest -v
```

For the web UI, with the API running, open a second terminal:

```powershell
.venv\Scripts\python.exe -m streamlit run ui.py --server.address 127.0.0.1
```

### Optional: use a local model

Without Ollama the app runs in **degraded** mode: rule-based analysis, BM25 keyword search and drafts built from document text. To enable the model and vector search, install Ollama, then:

```powershell
ollama pull llama3.2
ollama pull nomic-embed-text
```

Restart the API so it rebuilds the index. Settings are listed in `.env.example`.

## Architecture

```mermaid
flowchart LR
  UI[UI or API client] -->|JSON contract| API[FastAPI]
  API --> S[(SQLite sessions)]
  API --> A[analyze]
  subgraph LG[LangGraph workflow]
    A -->|nothing recognised| C[clarify]
    A --> R[retrieve]
    R -->|gaps, one retry| R
    R --> K[checklists]
    K --> D[draft]
    D --> V[validate]
    V -->|bad model text| X[revise]
    X --> V
    V --> F[finalize]
  end
  R --> RAG[RAG: Chroma or BM25] --> KB[(knowledge/)]
  R -.->|if RAG fails| MCP[MCP server, stdio]
  K --> MCP
  MCP --> KB
  H[Approver] -->|approve or reject| API
  A -.-> LLM[Ollama]
  D -.-> LLM
```

| Requirement step | Where |
|---|---|
| 1 Requirement intake | `POST /api/v1/requirements`, `app/agent/analysis.py` |
| 2 Knowledge retrieval | `app/rag.py` |
| 3 Agent orchestration | `app/agent/graph.py` |
| 4 MCP integration | `mcp_server/server.py`, `app/mcp_client.py` |
| 5 Solution drafting | `draft` node in `app/agent/graph.py` |
| 6 UI/API contract | `app/schemas.py`, `docs/openapi.json`, [docs/API.md](docs/API.md) |
| 7 Session management | `app/sessions.py` |
| 8 Error handling | fallbacks in the graph, error envelope in `app/main.py` |
| 9 Integration testing | `tests/`, [docs/TEST_RESULTS.md](docs/TEST_RESULTS.md) |
| 10 Demo | `scenarios/`, `demo.py`, [docs/DEMO_RESULTS.md](docs/DEMO_RESULTS.md) |

## Design documents

Requirements, HLD, LLD, sequence diagrams, threat model, reliability, cost, latency and trade-offs are in [docs/design](docs/design/README.md).

## Reused from earlier exercises

| Source folder | What was reused | What changed |
|---|---|---|
| `rag-pipeline-hardend` | Ollama embeddings, Chroma cosine search, distance threshold | Chunks by markdown section; BM25 fallback; document tags |
| `mcp-server-python` | `search_documents`, `get_checklist` | CXone content; fixed tokeniser range (`a-b` to `a-z`) and checklist f-string |
| `multi-agent-workflow` | Retry-on-gap routing and degraded-mode pattern | Rewritten for this workflow; no supervisor or per-agent timeouts |

## Failure behaviour

| Failure | Result |
|---|---|
| Ollama off or model missing | Rules, keyword search and document text; `status: degraded` |
| RAG index fails | Document search through MCP |
| MCP server unavailable | Draft without checklists; `/api/v1/tools` returns 503 |
| Both fail | Every capability marked for manual review |
| No documentation for a capability | `needs_review: true` and an open question |
| Requirement too vague | `status: needs_clarification` |
| Invalid input | 422 with the error envelope |

## Limitations

- No authentication, rate limiting or tenant isolation. Keep it on localhost. The approver's name is self-declared.
- Only emails and card numbers are masked. `data/sessions.db` is plain text, and syncs to the cloud if this folder is in OneDrive.
- Rule-based analysis matches keywords. It handles simple negation ("no chat", "without recording") but misses other forms ("chat is something we do not want", "get rid of our IVR") and paraphrases ("people give up after holding"). Check the detected capabilities before relying on a draft.
- Session context is the accumulated structured requirements; earlier message text is stored but not sent to the model.
- A follow-up can add requirements but cannot remove them. Start a new session instead.
- Documents and models are loaded once; restart after changing them.
- Session locking assumes a single API process.
