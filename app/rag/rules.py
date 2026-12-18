"""Structured rules read from the corpus at startup: depreciation, deductibles, consumables cap, total-loss
threshold, wording start dates, approval limits and circulars that vary them. Nothing here is typed in by hand,
so a changed data folder changes the rules."""
from __future__ import annotations
import re
from dataclasses import dataclass, field
from datetime import date
from functools import lru_cache

from .corpus import chunks


def _rows(md: str) -> list[list[str]]:
    out = []
    for l in md.splitlines():
        if l.startswith("|") and not l.startswith("|---"):
            out.append([c.strip() for c in l.strip().strip("|").split("|")])
    return out


def _pct(s: str) -> float | None:
    s = s.strip().lower()
    if s in ("nil", "0", "none"):
        return 0.0
    m = re.search(r"(\d+(?:\.\d+)?)\s*%", s)
    return float(m.group(1)) / 100 if m else None


def _money(s: str) -> int | None:
    m = re.search(r"₹\s*([\d,]+)", s) or re.search(r"\b([\d,]{4,})\b", s)
    return int(m.group(1).replace(",", "")) if m else None


@dataclass
class Wording:
    version: str
    file: str
    effective_from: str
    groups: dict = field(default_factory=dict)        # material group -> rate
    metal_bands: list = field(default_factory=list)   # (max_months or None, rate, label)
    deductible: list = field(default_factory=list)    # (max_cc or None, amount)
    consumables_cap: int | None = None
    total_loss_share: float = 0.75
    intimation: str | None = None


def _metal_bands(rows):
    bands = []
    for r in rows:
        if len(r) < 2 or _pct(r[1]) is None:
            continue
        label = r[0].lower()
        rate = _pct(r[1])
        nums = re.findall(r"(\d+)\s*(month|year)", label)
        if "above" in label or (label.startswith("exceeding") and "not exceeding" not in label):
            bands.append((None, rate, r[0]))
            continue
        if not nums:
            continue
        n, unit = nums[-1]
        months = int(n) * (12 if unit.startswith("year") else 1)
        bands.append((months, rate, r[0]))
    return bands


@lru_cache(maxsize=1)
def wordings() -> dict[str, Wording]:
    out = {}
    for c in chunks():
        if c["doc_type"] != "wording" or c["status"] != "in_force":
            continue
        v = c["version"]
        w = out.setdefault(v, Wording(v, c["file"], c.get("effective_from") or "1900-01-01"))
        loc = c["locator"]
        if loc.startswith("Schedule A"):
            rows = _rows(c["text"])
            for r in rows:
                if len(r) >= 2 and _pct(r[1]) is not None and "month" not in r[0].lower() and "year" not in r[0].lower():
                    w.groups[r[0]] = _pct(r[1])
            w.metal_bands = _metal_bands(rows)
        elif loc.startswith("Schedule B"):
            for r in _rows(c["text"]):
                if len(r) >= 2 and _money(r[1]):
                    cc = re.search(r"([\d,]+)\s*cc", r[0])
                    w.deductible.append((int(cc.group(1).replace(",", "")) if cc and "above" not in r[0].lower() else None, _money(r[1])))
        elif loc == "clause C4A":
            m = re.search(r"up to ₹\s*([\d,]+)", c["text"])
            w.consumables_cap = int(m.group(1).replace(",", "")) if m else None
        elif loc == "clause C7":
            m = re.search(r"exceeds (\d+)% of the IDV", " ".join(c["text"].split()))
            if m:
                w.total_loss_share = int(m.group(1)) / 100
        elif loc == "clause F1":
            m = re.search(r"within (\d+\s+(?:hours|days))", c["text"])
            w.intimation = m.group(1) if m else None
    return out


@lru_cache(maxsize=1)
def addendum() -> list[dict]:
    """Rate addenda for future policies (e.g. RC-2027-01 from 1 January 2027): groups and metal bands from the table image."""
    out = []
    for c in chunks():
        if c["doc_type"] == "rate_addendum" and c.get("from_image"):
            groups, rows = {}, []
            for l in c["text"].splitlines():
                m = re.match(r"(.+?)\s+(\d+%|Nil)$", l.strip())
                if m:
                    rows.append([m.group(1), m.group(2)])
            for r in rows:
                if not r[0].lower().startswith("metal"):
                    groups[r[0]] = _pct(r[1])
            metal = []
            for r in rows:
                if r[0].lower().startswith("metal"):
                    lab = r[0].lower()
                    if "above" in lab:
                        metal.append((None, _pct(r[1]), r[0]))
                    else:
                        n = re.findall(r"(\d+)\s*(month|year)", lab)
                        if n:
                            k, u = n[-1]
                            metal.append((int(k) * (12 if u.startswith("year") else 1), _pct(r[1]), r[0]))
            out.append({"file": c["file"], "effective_from": c.get("effective_from"), "groups": groups, "metal_bands": metal})
    return out


def wording_for(start_date: str) -> Wording:
    """Policy start date picks the wording (clause A2): the latest version whose start is on or before it."""
    ws = sorted(wordings().values(), key=lambda w: w.effective_from)
    chosen = ws[0]
    for w in ws:
        if w.effective_from <= start_date:
            chosen = w
    return chosen


MATERIAL_WORDS = {
    "plastic": ["plastic"], "rubber": ["rubber"], "nylon": ["nylon"], "fibreglass": ["fibreglass", "fiberglass"],
    "glass": ["glass"], "tyre": ["tyre"], "tube": ["tube"], "battery": ["batter"],
}


def group_rate(groups: dict, material: str) -> tuple[float | None, str | None]:
    words = MATERIAL_WORDS.get(material, [material])
    # prefer the most specific match ("fibreglass" before "glass")
    for g, rate in sorted(groups.items(), key=lambda kv: -len(kv[0])):
        gl = g.lower()
        if material == "glass" and "fibreglass" in gl:
            continue
        if any(w in gl for w in words):
            return rate, g
    return None, None


def metal_rate(bands, months: int) -> tuple[float, str]:
    for mx, rate, label in bands:
        if mx is not None and months <= mx:
            return rate, label
    for mx, rate, label in bands:
        if mx is None:
            return rate, label
    return bands[-1][1], bands[-1][2]


@lru_cache(maxsize=1)
def approval_limits() -> dict:
    """SOP section 5 (issued SOP only, never the version under review)."""
    lim = {}
    for c in chunks():
        if c["doc_type"] == "sop" and c["status"] == "in_force" and c["locator"] == "section 5":
            t = " ".join(c["text"].split())
            m = re.search(r"Claims Executive approves a payable amount up to ₹([\d,]+)", t)
            n = re.search(r"Claims Manager approves up to ₹([\d,]+)", t)
            if m:
                lim["Claims Executive"] = int(m.group(1).replace(",", ""))
            if n:
                lim["Claims Manager"] = int(n.group(1).replace(",", ""))
            lim["_source"] = f"{c['file']}, section 5"
    return lim


REGION_CITIES = {"West-3": ["Pune", "Kolhapur", "Satara"], "North-2": ["Delhi", "Gurugram", "Noida", "Ghaziabad"]}


def region_of(city: str | None) -> str | None:
    for r, cs in REGION_CITIES.items():
        if city in cs:
            return r
    return None
