"""Dense scores for hybrid retrieval. Chunk vectors are built once at ingest time and committed in
corpus/embeddings-<backend>.npy; only the query is embedded at answer time. Any failure -> no dense scores, and
retrieval falls back to BM25 alone.

Backends (EMBED_BACKEND):
  openrouter  embedding model on OpenRouter (text-embedding-3-large) (default when OPENROUTER_API_KEY is set): nothing bundled, so the
              Vercel function stays small. One call per new question, cached.
  fastembed   BGE-small (ONNX, CPU) run locally; used to measure the change offline.
"""
from __future__ import annotations
import hashlib, json, os
from functools import lru_cache
from pathlib import Path

import numpy as np

from .corpus import chunks, CORPUS_DIR

OR_MODEL = os.environ.get("EMBED_MODEL_OPENROUTER", "openai/text-embedding-3-large")  # D-037: best of 5 on eval/retrieval.jsonl
FE_MODEL = os.environ.get("EMBED_MODEL", "BAAI/bge-small-en-v1.5")
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


def backend() -> str:
    b = os.environ.get("EMBED_BACKEND")
    if b:
        return b
    if os.environ.get("OPENROUTER_API_KEY") and (Path(CORPUS_DIR) / "embeddings-openrouter.npy").exists():
        return "openrouter"         # chunk vectors must be pre-built at ingest; never embed 735 chunks on a cold start
    return "fastembed"


@lru_cache(maxsize=1)
def _fe():
    from fastembed import TextEmbedding
    return TextEmbedding(FE_MODEL, cache_dir=os.environ.get("EMBED_CACHE", str(Path(CORPUS_DIR).parent / ".models")))


_qcache: dict[str, list[float]] = {}


def _limits(query: bool) -> dict:
    """On AWS a question has a deadline, so its embedding gets 4 seconds and no retry. Elsewhere, and at ingest, as before."""
    from . import llm
    return {"timeout": max(0.5, llm.left(4)), "max_retries": 0} if query and llm.DEADLINE.get() else {"timeout": 20}


def _embed(texts: list[str], query: bool) -> np.ndarray:
    if backend() == "openrouter":
        from openai import OpenAI
        client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["OPENROUTER_API_KEY"], **_limits(query))
        out = []
        for i in range(0, len(texts), 64):
            r = client.embeddings.create(model=OR_MODEL, input=texts[i:i + 64])
            out += [d.embedding for d in r.data]
        m = np.array(out, dtype=np.float32)
    else:
        m = np.array(list(_fe().embed([QUERY_PREFIX + t for t in texts] if query else texts, batch_size=32)),
                     dtype=np.float32)
    return m / np.linalg.norm(m, axis=1, keepdims=True)


def _text(c):
    return f"{c['title']} | {c['locator']} | {c['heading']}\n{c['text']}"[:2000]


@lru_cache(maxsize=2)
def matrix(b: str) -> np.ndarray:
    cs = chunks()
    model = OR_MODEL if b == "openrouter" else FE_MODEL
    sig = hashlib.sha256(json.dumps([model] + [c["id"] + c.get("sha256", "") for c in cs]).encode()).hexdigest()[:16]
    p, meta = Path(CORPUS_DIR) / f"embeddings-{b}.npy", Path(CORPUS_DIR) / f"embeddings-{b}.sig"
    if p.exists() and meta.exists() and meta.read_text().strip() == sig:
        return np.load(p)
    m = _embed([_text(c) for c in cs], query=False)
    try:
        np.save(p, m); meta.write_text(sig)
    except OSError:
        pass
    return m


def scores(query: str, cand: list[int]) -> dict[int, float]:
    if os.environ.get("DENSE", "1") == "0":
        return {}
    b = backend()
    q = _qcache.get(b + query)
    if q is None:
        q = _embed([query], query=True)[0]
        _qcache[b + query] = q
    sims = matrix(b)[cand] @ q
    return {i: float(s) for i, s in zip(cand, sims)}
