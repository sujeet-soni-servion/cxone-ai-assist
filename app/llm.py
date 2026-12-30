"""Thin Ollama client. Every failure surfaces as LLMError so callers can fall back."""
import json
import time

import requests

from . import config


PROBE_TTL_S = 30
_probe: tuple[float, str, set[str]] | None = None


class LLMError(Exception):
    pass


def available_models() -> set[str]:
    """Names of locally pulled models; empty if Ollama is off or unreachable."""
    global _probe
    if not config.use_llm():
        return set()
    url = config.ollama_url()
    # cached so that an absent Ollama does not add seconds to every request
    if _probe and _probe[1] == url and time.monotonic() - _probe[0] < PROBE_TTL_S:
        return _probe[2]
    try:
        r = requests.get(f"{url}/api/tags", timeout=(0.5, 2))
        r.raise_for_status()
        names = {m["name"] for m in r.json().get("models", [])}
    except (requests.RequestException, ValueError, KeyError):
        names = set()
    names |= {n.split(":")[0] for n in names}
    _probe = (time.monotonic(), url, names)
    return names


def embed(texts: list[str]) -> list[list[float]]:
    try:
        r = requests.post(f"{config.ollama_url()}/api/embed", timeout=120,
                          json={"model": config.embed_model(), "input": texts})
        r.raise_for_status()
        return r.json()["embeddings"]
    except (requests.RequestException, ValueError, KeyError) as e:
        raise LLMError(f"embedding failed: {type(e).__name__}") from e


def chat_json(system: str, user: str) -> dict:
    body = {"model": config.chat_model(), "stream": False, "format": "json",
            "options": {"temperature": 0, "num_predict": 2000, "num_ctx": 8192},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
    try:
        r = requests.post(f"{config.ollama_url()}/api/chat", json=body, timeout=180)
        r.raise_for_status()
        out = json.loads(r.json()["message"]["content"])
    except (requests.RequestException, ValueError, KeyError) as e:
        raise LLMError(f"chat failed: {type(e).__name__}") from e
    if not isinstance(out, dict):
        raise LLMError("chat returned non-object JSON")
    return out
