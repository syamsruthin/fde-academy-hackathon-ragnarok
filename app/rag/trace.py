"""The path of one answer: steps, timings, passages and linked rules (D-064).

Collected per request in a context variable, so threads never mix. Returned only when asked for (/ask?trace=1); the
contract of a plain /ask is unchanged. It never holds model prompts, keys, or anything the asker's role may not see."""
from __future__ import annotations
import time
from contextvars import ContextVar

_cur: ContextVar[dict | None] = ContextVar("trace", default=None)


def start() -> dict:
    now = time.perf_counter()
    t = {"steps": [], "passages": [], "links": [], "route": None, "read_by": None, "written_by": "code", "_t0": now, "_last": now}
    _cur.set(t)
    return t


def step(name: str, detail: str = "") -> None:
    """Close the stage that just finished; its time is the time since the stage before it."""
    t = _cur.get()
    if t is not None:
        now = time.perf_counter()
        t["steps"].append({"name": name, "detail": detail, "ms": round((now - t["_last"]) * 1000)})
        t["_last"] = now


def get(key: str):
    return (_cur.get() or {}).get(key)


def note(**kw) -> None:
    t = _cur.get()
    if t is not None:
        t.update(kw)


def link(path: str) -> None:
    t = _cur.get()
    if t is not None and path not in t["links"]:
        t["links"].append(path)


def _snippet(text: str) -> str:
    t = " ".join(text.split())
    return (t[t.index("Subject:"):] if "Subject:" in t[:400] else t)[:240]        # skip a circular's letterhead


def passages(hits: list[dict], role: str) -> None:
    """Search only returns passages this role may see. Customers get the source names without the internal text."""
    t = _cur.get()
    if t is not None:
        t["passages"] = [{"source": h["source"], "path": h.get("_path"),
                          "text": _snippet(h["text"]) if role != "customer" else None} for h in hits]


def finish(t: dict, refused: bool) -> dict:
    out = {k: v for k, v in t.items() if not k.startswith("_")}
    out["ms"] = round((time.perf_counter() - t["_t0"]) * 1000)
    if refused:
        out["passages"], out["links"] = [], []
    return out
