"""MCP server exposing document search and checklist tools (stdio transport).

Adapted from ../mcp-server-python. Changes: searches the CXone knowledge folder,
CXone checklists, and two fixes (tokeniser range a-z; checklist f-string).
"""
import os
import re
from pathlib import Path

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

KB_DIR = Path(os.getenv("KNOWLEDGE_DIR") or Path(__file__).resolve().parent.parent / "knowledge")
MAX_QUERY_LEN = 200
READ_ONLY = ToolAnnotations(readOnlyHint=True, destructiveHint=False,
                            idempotentHint=True, openWorldHint=False)

mcp = FastMCP("CXone knowledge server", log_level="WARNING")

CHECKLISTS = {
    "discovery": ["Confirm channels, volumes and peak hours", "Confirm agent and supervisor counts",
                  "List integrations and their owners", "Agree success measures and target go-live date"],
    "voice": ["Order or port phone numbers", "Sign off IVR call flow and prompts",
              "Configure hours of operation and holidays", "Test invalid-input and no-input branches"],
    "digital": ["Obtain messaging provider approvals", "Set agent concurrency limits",
                "Test automation-to-agent hand-over"],
    "integration": ["Create least-privilege integration users", "Agree field mapping",
                    "Test lookup timeout and default route"],
    "security-compliance": ["Confirm recording consent wording", "Verify card data is masked or excluded",
                            "Set retention and deletion rules", "Review role-based access"],
    "go-live": ["Complete user acceptance testing", "Train agents and supervisors",
                "Agree rollback plan", "Staff a hypercare period"],
}


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


@mcp.tool(annotations=READ_ONLY)
def search_documents(query: str, max_results: int = 3) -> str:
    """Search the CXone knowledge base (markdown files) for a query.

    Args:
        query: Search text, 1-200 characters, e.g. "queued callback".
        max_results: Number of results to return, 1-10 (default 3).
    Returns matching document names with a relevance score and snippet.
    Read-only: never modifies any file.
    """
    if not query.strip():
        raise ValueError("query is required and must be a non-empty string")
    if len(query) > MAX_QUERY_LEN:
        raise ValueError(f"query too long (max {MAX_QUERY_LEN} characters)")
    if not 1 <= max_results <= 10:
        raise ValueError("max_results must be an integer between 1 and 10")
    terms = set(_tokens(query))
    if not terms:
        raise ValueError("query must contain letters or numbers")
    if not KB_DIR.is_dir():
        raise RuntimeError("knowledge base directory is unavailable")

    hits = []
    for f in sorted(KB_DIR.glob("*.md")):
        text = f.read_text(encoding="utf-8")
        words = _tokens(text)
        score = sum(words.count(t) for t in terms)
        if score:
            hits.append((score, f.name, " ".join(text.split())[:200]))
    if not hits:
        return f"No documents matched '{query}'."
    hits.sort(key=lambda h: (-h[0], h[1]))
    return "\n\n".join(f"[{n}] score={s}\n{snip}..." for s, n, snip in hits[:max_results])


@mcp.tool(annotations=READ_ONLY)
def get_checklist(topic: str) -> str:
    """Retrieve an implementation checklist. Read-only.

    Args:
        topic: One of "discovery", "voice", "digital", "integration",
        "security-compliance", "go-live" (case-insensitive). Use "list" to see topics.
    """
    key = topic.strip().lower()
    if key == "list":
        return "Available topics: " + ", ".join(sorted(CHECKLISTS))
    if key not in CHECKLISTS:
        raise ValueError(f"Unknown topic: '{topic}'. Available topics: " + ", ".join(sorted(CHECKLISTS)))
    return "\n".join(f"- [ ] {item}" for item in CHECKLISTS[key])


if __name__ == "__main__":
    mcp.run(transport="stdio")
