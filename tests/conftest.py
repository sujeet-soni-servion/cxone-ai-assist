import pytest
from fastapi.testclient import TestClient

from app import rag
from app.main import app


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    """Offline and deterministic by default, with a throwaway session database."""
    monkeypatch.setenv("USE_LLM", "off")
    monkeypatch.setenv("SESSION_DB", str(tmp_path / "sessions.db"))
    rag.reset()
    yield
    rag.reset()


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c
