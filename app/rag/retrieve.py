"""Hybrid retrieval over the corpus: metadata filter first, then BM25 (and embeddings when available), merged with
reciprocal rank fusion, boosted by document authority, with one hop along cross-references."""
from __future__ import annotations
import math, os, re
from functools import lru_cache

import httpx

from . import llm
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
    except Exception as e:
        print(f"dense retrieval off: {type(e).__name__}: {e}")
        return {}


def search(query: str, role: str = "claims_executive", k: int = 6, where=None, include_inactive=False,
           boost_authority=True, version: str | None = None) -> list[dict]:
    ix = index()
    cand = [i for i, d in enumerate(ix.docs) if visible(d, role, include_inactive) and (where is None or where(d))
            and not (version and d["doc_type"] == "wording" and d.get("version") != version)]
    q = tokens(query)
    lex = ix.bm25(q, cand)
    dense = _embed_scores(query, cand)
    fused = {}
    for scores, w in ((lex, LEX_WEIGHT), (dense, DENSE_WEIGHT)):
        for r, (i, _) in enumerate(sorted(scores.items(), key=lambda x: -x[1])[:40]):
            fused[i] = fused.get(i, 0) + w / (RRF_K + r)
    if boost_authority:
        for i in fused:
            fused[i] *= 1 + ix.docs[i].get("authority", 0) / AUTHORITY_SCALE
    if os.environ.get("RECORD_PRIOR", "1") == "1" and not RECORD_HINT.search(query):
        for i in fused:          # claim records answer questions about a claim, not questions about a rule
            if ix.docs[i]["doc_type"] in RECORD_TYPES:
                fused[i] *= 0.5
    order = sorted(fused.items(), key=lambda x: -x[1])
    if os.environ.get("DEDUP_VERSIONS", "0") == "1":
        order = dedup_versions(order, ix)
    ranked = [ix.docs[i] for i, _ in order[:k]]
    return follow_rules(ranked, query, role, version)


def follow_rules(ranked: list[dict], query: str, role: str, version: str | None = None) -> list[dict]:
    """Add the passages that decide the ones found: amendments, circulars, cited clauses and definitions, up to three
    links away and in any file (graph.py, D-063). RULE_GRAPH=0 goes back to one step within the same file."""
    if os.environ.get("RULE_GRAPH", "1") != "1":
        return follow_refs(ranked, role)
    from . import graph
    return ranked + graph.walk(ranked, query, lambda c: visible(c, role), version)


RERANK_MODEL = os.environ.get("RERANK_MODEL", "cohere/rerank-5-fast")


def rerank(query: str, hits: list[dict]) -> list[dict]:
    """Put the passages that answer the question first. The rule graph and the cover and add-on rules add passages at the
    end of the list, where the deciding one was often last. Order only: nothing is dropped, because cutting the list to 8
    lost linked rules on 3 of 15 questions. Any failure keeps the order as it was. RERANK=0 turns it off."""
    key = os.environ.get("OPENROUTER_API_KEY")
    if os.environ.get("RERANK", "1") != "1" or not key or len(hits) < 2:
        return hits
    k = (query, tuple(h["id"] for h in hits))
    if k not in _ranked:
        try:
            docs = [f"{h['source']} (heading \"{h['heading']}\")\n{h['text'][:1500]}" for h in hits]
            r = httpx.post("https://openrouter.ai/api/v1/rerank", timeout=max(0.5, llm.left(3)), headers={"Authorization": f"Bearer {key}"},
                           json={"model": RERANK_MODEL, "query": query, "documents": docs})
            order = [x["index"] for x in r.raise_for_status().json()["results"]]
            if sorted(order) != list(range(len(hits))):
                raise ValueError("incomplete ranking")
            _ranked[k] = order
        except Exception as e:
            print(f"rerank off for this question: {type(e).__name__} {str(e)[:120]}")
            return hits
    return [hits[i] for i in _ranked[k]]


_ranked: dict[tuple, list[int]] = {}
AUTHORITY_SCALE = float(os.environ.get("AUTHORITY_SCALE", 3000))
RRF_K = float(os.environ.get("RRF_K", 60))
LEX_WEIGHT = float(os.environ.get("LEX_WEIGHT", 1))
DENSE_WEIGHT = float(os.environ.get("DENSE_WEIGHT", 2))   # D-058: dense counts double in RRF (recall@1 57% -> 64%)
RECORD_TYPES = {"approval_email", "claim_evidence", "call_transcript"}
RECORD_HINT = re.compile(r"\b(CL|SV|G)-\d|recording|call|chat|letter|fax|field note|screenshot|email|scan", re.I)


def dedup_versions(order, ix):
    """Wording v3, v4 and v5 repeat most clauses word for word, so one question can fill the top 5 with the same
    clause three times. Keep the best-ranked copy of each (doc_type, locator) for wordings; which version governs a
    policy is decided later by code (rules.wording_for), not by retrieval."""
    best, rank = {}, {}
    for n, (i, s) in enumerate(order):
        d = ix.docs[i]
        key = (d["doc_type"], d["locator"]) if d["doc_type"] == "wording" else d["id"]
        rank.setdefault(key, (n, s))
        if key not in best or (d.get("version") or "") > (ix.docs[best[key]].get("version") or ""):
            best[key] = i                     # newest wording version, at the best rank any copy reached
    return [(best[k], s) for k, (n, s) in sorted(rank.items(), key=lambda x: x[1][0])]


REF = re.compile(r"(?:see|under|in|per|as per)\s+(?:section\s+)?(\d{1,2}\.\d{1,2})|Annexure ([A-E])|endorsement (E-\d{2})|clause ([A-Z]\d{1,2}[A-Z]?)", re.I)


def follow_refs(ranked: list[dict], role: str) -> list[dict]:
    """The earlier version, kept for comparison. One hop: a chunk that points to a section, annexure or endorsement pulls that chunk in, from the same file."""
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
