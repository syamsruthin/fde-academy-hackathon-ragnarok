"""Hybrid retrieval over the corpus: metadata filter first, then BM25 (and embeddings when available), merged with
reciprocal rank fusion, boosted by document authority, with one hop along cross-references."""
from __future__ import annotations
import math, os, re
from functools import lru_cache

from .corpus import chunks

STOP = set("a an the of to in on for and or is are was were be by with at from as that this it its what which who how "
           "does do did can could will would should my our your their i we you they me there any if than then".split())
SYN = {  # domain synonyms so different words reach the same rule (F5)
    "rc": ["registration", "certificate"], "tow": ["towing", "tow"],
    "towing": ["tow"], "flatbed": ["towing", "tow"], "hauled": ["towing"], "zero": ["nil"], "dep": ["depreciation"],
    "nil": ["zero"], "report": ["intimate", "intimation"], "intimated": ["intimation"], "ncb": ["bonus", "claim"],
    "consumables": ["consumable"], "garage": ["garage", "network"], "cashless": ["network", "cashless"],
    "fibreglass": ["fibreglass", "fiberglass"], "spoiler": ["fibreglass", "spoiler"],
}


def tokens(text: str) -> list[str]:
    out = []
    for w in re.findall(r"[a-z0-9]+(?:\.[0-9]+)?", text.lower()):
        if w in STOP:
            continue
        out.append(w)
        out += SYN.get(w, [])
    return out


ALLOWED_STATUS = {"in_force"}


def visible(c: dict, role: str, include_inactive=False) -> bool:
    if c.get("restricted") == "siu" and role != "claims_manager":
        return False
    if c.get("restricted") == "it_internal":
        return False
    if c["doc_type"] in ("not_claims",):
        return False
    if not include_inactive and c["status"] not in ALLOWED_STATUS:
        return False
    if not include_inactive and (c.get("effective_from") or "") > "2026-12-18" and c["doc_type"] != "wording":
        return False          # approved but not yet in force (e.g. a rate card for 2027 policies)
    return True


class Index:
    def __init__(self, docs: list[dict]):
        self.docs = docs
        self.toks = [tokens(f"{d['title']} {d['locator']} {d['heading']} {d['text']}") for d in docs]
        self.df = {}
        for t in self.toks:
            for w in set(t):
                self.df[w] = self.df.get(w, 0) + 1
        self.avg = sum(len(t) for t in self.toks) / max(len(self.toks), 1)
        self.N = len(docs)
        self.tf = [{} for _ in docs]
        for i, t in enumerate(self.toks):
            for w in t:
                self.tf[i][w] = self.tf[i].get(w, 0) + 1

    def bm25(self, q: list[str], cand: list[int], k1=1.4, b=0.6) -> dict[int, float]:
        s = {}
        for i in cand:
            sc, L = 0.0, len(self.toks[i])
            for w in set(q):
                f = self.tf[i].get(w)
                if not f:
                    continue
                idf = math.log(1 + (self.N - self.df[w] + 0.5) / (self.df[w] + 0.5))
                sc += idf * f * (k1 + 1) / (f + k1 * (1 - b + b * L / self.avg))
            if sc > 0:
                s[i] = sc
        return s


@lru_cache(maxsize=1)
def index() -> Index:
    return Index(chunks())


def _embed_scores(query: str, cand: list[int]) -> dict[int, float]:
    """Optional dense scores (fastembed BGE-small) when the model is available; silently skipped otherwise."""
    try:
        from .dense import scores
        return scores(query, cand)
    except Exception:
        return {}


def search(query: str, role: str = "claims_executive", k: int = 6, where=None, include_inactive=False,
           boost_authority=True) -> list[dict]:
    ix = index()
    cand = [i for i, d in enumerate(ix.docs) if visible(d, role, include_inactive) and (where is None or where(d))]
    q = tokens(query)
    lex = ix.bm25(q, cand)
    dense = _embed_scores(query, cand)
    fused = {}
    for scores in (lex, dense):
        for r, (i, _) in enumerate(sorted(scores.items(), key=lambda x: -x[1])[:40]):
            fused[i] = fused.get(i, 0) + 1 / (60 + r)
    if boost_authority:
        for i in fused:
            fused[i] *= 1 + ix.docs[i].get("authority", 0) / 400
    ranked = [ix.docs[i] for i, _ in sorted(fused.items(), key=lambda x: -x[1])[:k]]
    return follow_refs(ranked, role)


REF = re.compile(r"(?:see|under|in|per|as per)\s+(?:section\s+)?(\d{1,2}\.\d{1,2})|Annexure ([A-E])|endorsement (E-\d{2})|clause ([A-Z]\d{1,2}[A-Z]?)", re.I)


def follow_refs(ranked: list[dict], role: str) -> list[dict]:
    """One hop: a chunk that points to a section, annexure or endorsement pulls that chunk in, from the same file."""
    out, seen = list(ranked), {d["id"] for d in ranked}
    ix = index()
    for d in ranked[:3]:
        for m in REF.finditer(d["text"]):
            sec, ann, end, cl = m.groups()
            for e in ix.docs:
                if e["id"] in seen or e["file"] != d["file"] or not visible(e, role):
                    continue
                loc = e["locator"]
                if (sec and loc == f"section {sec}") or (ann and loc.startswith(f"Annexure {ann}")) or \
                   (end and loc.endswith(end.upper())) or (cl and loc == f"clause {cl.upper()}"):
                    out.append(e); seen.add(e["id"])
    return out
