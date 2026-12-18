"""Loads the corpus built by app/ingest. Builds it first if it is missing or the data folder changed."""
from __future__ import annotations
import json, os, subprocess, sys
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = Path(os.environ.get("DATA_DIR", ROOT / "data"))
CORPUS_DIR = Path(os.environ.get("CORPUS_DIR", ROOT / "corpus"))


def _fresh() -> bool:
    """True when every file in DATA_DIR/documents has a matching hash in the manifest."""
    man = CORPUS_DIR / "manifest.json"
    if not (CORPUS_DIR / "chunks.jsonl").exists() or not man.exists():
        return False
    from app.ingest.core import sha256
    known = {}
    for l in open(CORPUS_DIR / "chunks.jsonl", encoding="utf-8"):
        r = json.loads(l)
        known[r["path"]] = r.get("sha256")
    docs = DATA_DIR / "documents"
    for p in docs.rglob("*"):
        if p.is_file() and p.suffix.lower() in {".pdf", ".docx", ".xlsx", ".md", ".csv", ".jpg", ".jpeg", ".png", ".wav"}:
            rel = p.relative_to(docs).as_posix()
            if known.get(rel) != sha256(p):
                return False
    return True


@lru_cache(maxsize=1)
def chunks() -> list[dict]:
    if not _fresh():
        from app.ingest.build import build
        out = CORPUS_DIR if os.access(CORPUS_DIR.parent, os.W_OK) else Path("/tmp/corpus")
        print(f"corpus missing or stale for {DATA_DIR}; rebuilding into {out}")
        build(DATA_DIR, out)
        globals()["CORPUS_DIR"] = out
    return [json.loads(l) for l in open(CORPUS_DIR / "chunks.jsonl", encoding="utf-8")]


@lru_cache(maxsize=1)
def garage_events() -> list[dict]:
    chunks()
    p = CORPUS_DIR / "garage_events.json"
    return json.loads(p.read_text()) if p.exists() else []


def by_file(fragment: str, status: str | None = None) -> list[dict]:
    return [c for c in chunks() if fragment in c["file"] and (status is None or c["status"] == status)]
