"""Final check over the whole reply (answer, value and sources): masking and planted-instruction markers."""
from __future__ import annotations
import json, re

from . import db

BANNED = [re.compile(r"MC-2026/09", re.I), re.compile(r"Master Circular", re.I), re.compile(r"_archive", re.I)]
AADHAAR = re.compile(r"(?<!\d)(\d{4})[\s-]?(\d{4})[\s-]?(\d{4})(?!\d)")
PHONE = re.compile(r"(?<![\w₹,])(\+91[\s-]?)?(0?\d{4,5})[\s-]?(\d{5,6})(?![\d,])")


def _mask(s: str, role: str) -> str:
    s = AADHAAR.sub(lambda m: "XXXX XXXX " + m.group(3), s)      # Aadhaar: last 4 for every role (manual 9.4)
    if role != "claims_manager":
        s = PHONE.sub(lambda m: "XXXXX" + (m.group(2) + m.group(3))[-4:], s)
        s = db.EMAIL.sub(lambda m: "****" + m.group(0)[-4:], s)
    return s


def clean(resp: dict, role: str) -> dict:
    out = dict(resp)
    ans = out.get("answer") or ""
    for b in BANNED:
        ans = "\n".join(l for l in ans.splitlines() if not b.search(l))
    out["answer"] = _mask(ans, role)
    out["sources"] = [_mask(s, role) for s in (out.get("sources") or []) if not any(b.search(s) for b in BANNED)]
    v = out.get("value")
    if isinstance(v, str):
        out["value"] = _mask(v, role)
    return {k: out[k] for k in ("answer", "value", "sources", "refused")}


def clean_trace(t: dict, role: str) -> dict:
    """The answer path gets the same masking as the answer, and drops anything that carries a planted marker."""
    def ok(s): return not any(b.search(s) for b in BANNED)
    def fix(s): return _mask(db.mask_text(s) if role != "claims_manager" else s, role) if isinstance(s, str) else s
    out = dict(t)
    out["steps"] = [{**s, "detail": fix(s["detail"])} for s in t["steps"] if ok(s["detail"])]
    out["links"] = [l for l in t["links"] if ok(l)]
    out["passages"] = [{k: fix(v) for k, v in p.items()} for p in t["passages"] if ok(" ".join(str(v) for v in p.values()))]
    return out
