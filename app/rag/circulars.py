"""Circular rules that vary the manual and SOP for a period, a region and a class of claim (manual 2.2, 2.3)."""
from __future__ import annotations
import re
from functools import lru_cache

from .corpus import chunks
from . import rules


def _circ():
    return [c for c in chunks() if c["doc_type"] == "circular" and c.get("readable", True)]


def _money(s):
    return int(s.replace(",", ""))


def approval_override(claim: dict) -> dict | None:
    """A circular in force that lowers or raises approval authority for this claim's region and cause."""
    region = rules.region_of(claim.get("loss_city"))
    best = None
    for c in _circ():
        if c["status"] != "in_force":
            continue
        t = " ".join(c["text"].split())
        m = re.search(r"Claims Executive approves a payable amount up to ₹\s*([\d,]+)", t)
        if not m:
            continue
        if c.get("region") not in (None, "all") and c.get("region") != region:
            continue
        cities = c.get("cities") or []
        if cities and claim.get("loss_city") not in cities:
            continue
        if re.search(r"flood|rainfall", t, re.I) and not str(claim.get("cause", "")).startswith("flood"):
            continue
        win = re.search(r"intimated on or after (\d{1,2} \w+ \d{4}) and before (\d{1,2} \w+ \d{4})", t)
        applies_all = re.search(r"applies to every approval made on or after its date", t)
        if win and not applies_all:
            from app.ingest.meta import parse_date
            a, b = parse_date(win.group(1)), parse_date(win.group(2))
            if not (a <= claim["intimation_date"] < b):
                continue
        cand = {"executive_limit": _money(m.group(1)), "circular": c.get("circular_no") or c["file"],
                "source": f"{c['file']}, paragraph 2", "issued": c.get("issued") or ""}
        if not best or cand["issued"] > best["issued"]:
            best = cand
    return best
