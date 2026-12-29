"""Links between rules, read from the documents, and a walk along them (D-063).

An edge says how one passage bears on another:
  amended by   a manual section -> the endorsement in Annexure C that changes it (manual 1.10)
  varied by    a rule -> a circular in force on the same subject (manual 2.2)
  withdrawn by a circular -> the later circular that withdraws it (manual 2.3)
  refers to    a passage -> the section, clause, schedule, annexure or circular it cites, in any file
  defined in   a passage -> the definition of a term it uses (manual section 1)
Search finds passages that look like the question. The walk adds the ones that decide it but use other words."""
from __future__ import annotations
import heapq, math, re
from functools import lru_cache

from .corpus import chunks

WEIGHT = {"amended by": 1.0, "varied by": 0.95, "withdrawn by": 0.95, "refers to": 0.7, "defined in": 0.6}
RULE_DOCS = {"manual", "sop", "circular", "wording", "addon_wording", "surveyor_guidelines", "grievance_policy",
             "regional_memo", "rate_addendum", "rate_table", "labour_rate_card"}
# The same subject said in different documents: how a base rule meets the circulars that vary it without citing it.
SUBJECTS = {
    "approval authority": re.compile(r"approves? (?:a payable amount )?up to ₹", re.I),
    "photo assessment": re.compile(r"assess\w* on photographs|settled on photographs", re.I),
    "intimation limit": re.compile(r"intimated within|must intimate|intimation date against", re.I),
}
MANUAL, SOP, WORDING, ADDON = "manual", "sop", "wording", "addon_wording"
CIRC = re.compile(r"LS/CL/\d{4}/\d+")
SEC = re.compile(r"(?<![\d.₹,])(\d{1,2}\.\d{1,2})(?![\d%])")
SOP_SEC = re.compile(r"SOP(?:,)? section (\d{1,2})", re.I)
CLAUSE = re.compile(r"\b(?:clauses?|exceptions?)\s+([A-Z]\d{1,2}[A-Z]?)(?:\s*(?:,|and|to)\s*([A-Z]\d{1,2}[A-Z]?))?")
SCHED = re.compile(r"\bSchedule ([A-C])\b")
ANNEX = re.compile(r"\bAnnexure ([A-E])\b")
ADDON_CLAUSE = re.compile(r"^[NKP]\d")


def _flat(c):
    return " ".join(c["text"].split())


@lru_cache(maxsize=1)
def edges() -> dict[int, list[tuple[str, int]]]:
    cs = chunks()
    out: dict[int, set] = {i: set() for i in range(len(cs))}
    at: dict[tuple, list[int]] = {}
    for i, c in enumerate(cs):
        if c["status"] in ("other_insurer", "draft", "proposed"):
            continue
        at.setdefault((c["doc_type"], c["locator"]), []).append(i)
        if c["doc_type"] == "wording" and c["locator"].startswith("Schedule"):
            at.setdefault((WORDING, c["locator"][:10]), []).append(i)
        if c["doc_type"] == "manual" and c["locator"].startswith("Annexure") and not c.get("endorsement"):
            at.setdefault((MANUAL, c["locator"][:10]), []).append(i)
    circ = {c["circular_no"]: i for i, c in enumerate(cs) if c.get("circular_no")}
    terms = []
    for i, c in enumerate(cs):
        m = re.match(r"([A-Z][\w\- ]{3,30}?):", _flat(c)) if c["doc_type"] == MANUAL and c["locator"].startswith("section 1.") else None
        if m:
            stem = m.group(1)[:-1] + "(?:y|ies)" if m.group(1).endswith("y") else re.escape(m.group(1)) + "(?:s|es)?"
            terms.append((re.compile(rf"\b{stem}\b", re.I), i))
    subject = {s: [i for i, c in enumerate(cs) if c["doc_type"] in RULE_DOCS
                   and c["status"] not in ("draft", "proposed") and rx.search(_flat(c))] for s, rx in SUBJECTS.items()}

    def link(i, how, key):
        for j in at.get(key, []):
            if j != i:
                out[i].add((how, j))

    for i, c in enumerate(cs):
        dt = c["doc_type"]
        if dt not in RULE_DOCS or c["status"] in ("other_insurer", "draft", "proposed"):
            continue
        t = _flat(c)
        if c.get("endorsement"):
            for j in at.get((MANUAL, f"section {c.get('amends')}"), []) + at.get((MANUAL, str(c.get("amends"))), []):
                out[j].add(("amended by", i)); out[i].add(("refers to", j))
            continue
        for no in set(CIRC.findall(t)) - {c.get("circular_no")}:
            if no in circ:
                out[i].add(("refers to", circ[no]))
        for no in c.get("withdraws") or []:
            if no in circ:
                out[circ[no]].add(("withdrawn by", i))
        if dt == MANUAL or re.search(r"Motor Claims Manual", t):
            for s in SEC.findall(t):
                link(i, "refers to", (MANUAL, f"section {s}"))
        for s in SOP_SEC.findall(t):
            link(i, "refers to", (SOP, f"section {s}"))
        for pair in CLAUSE.findall(t):
            for cl in filter(None, pair):
                link(i, "refers to", (ADDON if ADDON_CLAUSE.match(cl) else WORDING, f"clause {cl}"))
        for s in SCHED.findall(t):
            link(i, "refers to", (WORDING, f"Schedule {s}"))
        if dt == MANUAL or re.search(r"Motor Claims Manual", t):
            for s in ANNEX.findall(t):
                link(i, "refers to", (MANUAL, f"Annexure {s}"))
        if not c["locator"].startswith("section 1."):
            for rx, j in terms:
                if j != i and rx.search(t):
                    out[i].add(("defined in", j))
    for members in subject.values():
        for i in members:
            for j in members:
                if i != j and cs[j]["doc_type"] == "circular" and \
                        (cs[i]["doc_type"] != "circular" or (cs[i].get("issued") or "") < (cs[j].get("issued") or "")):   # only a later circular varies an earlier one
                    out[i].add(("varied by", j))
    return {i: sorted(s, key=lambda e: (-WEIGHT[e[0]], e[1])) for i, s in out.items()}


def name(c: dict) -> str:
    """A short name for a passage, for the path shown to people."""
    if c.get("circular_no"):
        return f"circular {c['circular_no']}"
    if c.get("endorsement"):
        return f"endorsement {c['endorsement']}"
    label = {"manual": "manual", "sop": "SOP", "wording": f"wording {c.get('version')}", "addon_wording": "add-on wording"}
    return f"{label.get(c['doc_type'], c['title'])} {c['locator'].replace('section ', '')}"


def walk(starts: list[dict], question: str, allowed, version: str | None = None, budget: int = 8, depth: int = 3) -> list[dict]:
    """Best-first from the search hits. `allowed(chunk)` is the same access and in-force filter search uses. A passage that
    is only out of force (a withdrawn circular) is walked through but never returned; a restricted one is never entered.
    Wording clauses are kept to the governing version when it is known."""
    cs, es = chunks(), edges()
    pos = _pos()
    words = {w[:6] for w in re.findall(r"[a-z]{4,}", question.lower())}
    seen = {pos[s["id"]] for s in starts}
    heap = []

    def push(i, score, d, path):
        for how, j in es.get(i, []):
            c = cs[j]
            if j in seen or c.get("restricted") not in (None, "none"):
                continue
            if c["doc_type"] == WORDING and version and c.get("version") != version:
                continue
            text = _flat(c).lower()
            overlap = sum(1 for w in words if w in text) / max(len(words), 1)
            s = score * WEIGHT[how] * (0.4 + overlap)
            if how == "defined in":            # a term few passages use ("Metro City") says more than "Claims Executive"
                s /= 1 + math.log(_uses().get(j, 1)) / 2
            heapq.heappush(heap, (-s, d, j, f"{path} → {how} → {name(c)}"))

    for r, s in enumerate(starts[:5]):
        push(pos[s["id"]], 1 / (1 + 0.15 * r), 1, name(s))
    out = []
    while heap and len(out) < budget:
        neg, d, j, path = heapq.heappop(heap)
        if j in seen:
            continue
        seen.add(j)
        if allowed(cs[j]):
            out.append({**cs[j], "_path": path})
        if d < depth:
            push(j, -neg, d + 1, path)
    return out


@lru_cache(maxsize=1)
def _uses() -> dict[int, int]:
    n: dict[int, int] = {}
    for es in edges().values():
        for how, j in es:
            if how == "defined in":
                n[j] = n.get(j, 0) + 1
    return n


@lru_cache(maxsize=1)
def _pos() -> dict[str, int]:
    return {c["id"]: i for i, c in enumerate(chunks())}


def between(sources: list[str]) -> list[str]:
    """Links among the passages an answer already cites, for answers that code worked out without a search."""
    cs, es = chunks(), edges()
    cited = {i for i, c in enumerate(cs) for s in sources if s.split(",")[0] == c["file"].split("/")[-1] or s.startswith(c["file"])
             if c["doc_type"] == "circular" or c["locator"] in s}
    found = {(i, j, how) for i in cited for how, j in es.get(i, []) if j in cited}
    strong = {(j, i) for i, j, how in found if how != "refers to"}        # "amended by" already says the way back
    return sorted({f"{name(cs[i])} → {how} → {name(cs[j])}" for i, j, how in found if not (how == "refers to" and ((i, j) in strong or (j, i) in strong))})
