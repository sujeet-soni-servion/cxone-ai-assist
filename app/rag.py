"""RAG retrieval over the knowledge folder.

Adapted from ../rag-pipeline-hardend: Ollama embeddings + Chroma cosine search,
with a distance threshold. Falls back to BM25 keyword search when embeddings
are not available, so the app still works without Ollama.
"""
import math
import re
from collections import Counter

import chromadb
from chromadb.config import Settings
from pypdf import PdfReader

from . import config, llm

MAX_CHUNK_CHARS = 1200
STOPWORDS = set("a an and are as at be by can for from in into is it of on or our that the their "
                "this to we with need needs want".split())


class RetrievalError(Exception):
    pass


def tokens(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOPWORDS]


def _split(text: str, max_chars: int = MAX_CHUNK_CHARS) -> list[str]:
    """Merge paragraphs/lines up to max_chars so bullet lists stay together."""
    out, buf = [], ""
    for line in text.splitlines():
        while len(line) > max_chars:
            out, line = out + [line[:max_chars]], line[max_chars:]
        if buf and len(buf) + len(line) + 1 > max_chars:
            out, buf = out + [buf], ""
        buf = f"{buf}\n{line}" if buf else line
    return [c.strip() for c in out + [buf] if c.strip()]


def _markdown_chunks(path):
    text = path.read_text(encoding="utf-8")
    head, *sections = re.split(r"(?m)^## +", text)
    title = next((l[2:].strip() for l in head.splitlines() if l.startswith("# ")), path.stem)
    tag_line = next((l[5:] for l in head.splitlines() if l.startswith("Tags:")), "")
    tags = {t.strip().lower() for t in tag_line.split(",") if t.strip()}
    if not sections:
        sections = ["Content\n" + head]
    for section in sections:
        name, _, body = section.partition("\n")
        for part in _split(body):
            yield {"source": path.name, "title": title, "tags": tags, "section": name.strip(), "text": part}


def _pdf_chunks(path):
    for page_no, page in enumerate(PdfReader(path).pages, 1):
        for part in _split(page.extract_text() or ""):
            yield {"source": path.name, "title": path.stem, "tags": set(),
                   "section": f"page {page_no}", "text": part}


class KnowledgeBase:
    def __init__(self):
        self.chunks: list[dict] = []
        self.warnings: list[str] = []
        self._collection = None
        self._load()
        self._df = Counter(t for c in self.chunks for t in set(c["terms"]))
        self._avg_len = sum(len(c["terms"]) for c in self.chunks) / max(len(self.chunks), 1)
        self._build_vectors()

    @property
    def mode(self) -> str:
        return "vector" if self._collection is not None else "keyword"

    def _load(self):
        folder = config.knowledge_dir()
        if not folder.is_dir():
            raise RetrievalError("knowledge folder not found")
        for path in sorted(folder.iterdir()):
            reader = {".md": _markdown_chunks, ".pdf": _pdf_chunks}.get(path.suffix.lower())
            if not reader:
                continue
            try:
                for n, chunk in enumerate(reader(path)):
                    chunk["ref_id"] = f"{path.name}#{n}"
                    chunk["terms"] = tokens(f"{chunk['title']} {chunk['section']} {chunk['text']}")
                    self.chunks.append(chunk)
            except Exception as e:  # noqa: BLE001 - one bad file must not take down the index
                self.warnings.append(f"skipped {path.name}: {type(e).__name__}")
        if not self.chunks:
            raise RetrievalError("knowledge folder has no readable documents")

    def _build_vectors(self):
        if config.embed_model() not in llm.available_models():
            return
        try:
            client = chromadb.EphemeralClient(settings=Settings(anonymized_telemetry=False))
            try:
                client.delete_collection("cxone")
            except Exception:  # noqa: BLE001 - nothing to delete on first build
                pass
            col = client.create_collection("cxone", metadata={"hnsw:space": "cosine"})
            docs = [f"{c['title']} - {c['section']}\n{c['text']}" for c in self.chunks]
            col.add(ids=[c["ref_id"] for c in self.chunks], documents=docs, embeddings=llm.embed(docs))
            self._collection = col
        except Exception as e:  # noqa: BLE001
            self.warnings.append(f"vector index unavailable, using keyword search: {type(e).__name__}")

    def _bm25(self, terms: list[str], chunk: dict, k1=1.5, b=0.75) -> float:
        tf, n, score = Counter(chunk["terms"]), len(self.chunks), 0.0
        for t in set(terms):
            if tf[t]:
                idf = math.log(1 + (n - self._df[t] + 0.5) / (self._df[t] + 0.5))
                norm = 1 - b + b * len(chunk["terms"]) / self._avg_len
                score += idf * tf[t] * (k1 + 1) / (tf[t] + k1 * norm)
        return score

    def search(self, query: str, k: int = 3, tag: str | None = None, strict: bool = True) -> list[dict]:
        """Top-k chunks. `tag` limits to documents carrying it (untagged documents always qualify).
        `strict` applies the vector distance threshold."""
        pool = {c["ref_id"]: c for c in self.chunks if not tag or not c["tags"] or tag in c["tags"]}
        if not pool:
            return []
        scored = None
        if self._collection is not None:
            try:
                res = self._collection.query(query_embeddings=llm.embed([query]), n_results=len(self.chunks))
                scored = [(1 - d, i) for i, d in zip(res["ids"][0], res["distances"][0])
                          if i in pool and (not strict or d <= config.max_distance())]
            except Exception as e:  # noqa: BLE001
                self.warnings.append(f"vector query failed, used keyword search: {type(e).__name__}")
        if scored is None:
            terms = tokens(query)
            scored = [(s, i) for i, c in pool.items() if (s := self._bm25(terms, c)) > 0]
        scored.sort(key=lambda x: (-x[0], x[1]))
        return [{**pool[i], "score": round(float(s), 3)} for s, i in scored[:k]]

    def section(self, source: str, name: str) -> list[dict]:
        return [c for c in self.chunks if c["source"] == source and c["section"].lower() == name.lower()]


_kb: KnowledgeBase | None = None


def get_kb() -> KnowledgeBase:
    global _kb
    if _kb is None:
        _kb = KnowledgeBase()
    return _kb


def reset():
    global _kb
    _kb = None
