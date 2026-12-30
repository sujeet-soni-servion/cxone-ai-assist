"""Settings, read from environment (and .env) at call time so tests can override them."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def path(name: str, default: str) -> Path:
    p = Path(os.getenv(name) or default)
    return p if p.is_absolute() else ROOT / p


def knowledge_dir() -> Path:
    return path("KNOWLEDGE_DIR", "knowledge")


def session_db() -> Path:
    return path("SESSION_DB", "data/sessions.db")


def mcp_server() -> Path:
    return path("MCP_SERVER_PATH", "mcp_server/server.py")


def ollama_url() -> str:
    return os.getenv("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")


def chat_model() -> str:
    return os.getenv("CHAT_MODEL", "llama3.2")


def embed_model() -> str:
    return os.getenv("EMBED_MODEL", "nomic-embed-text")


def use_llm() -> bool:
    return os.getenv("USE_LLM", "auto").lower() != "off"


def max_distance() -> float:
    return float(os.getenv("MAX_DISTANCE", "0.6"))
