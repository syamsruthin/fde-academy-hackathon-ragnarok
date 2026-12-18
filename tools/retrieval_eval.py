"""Retrieval-only evaluation: is the deciding clause in the top 1 / top 5 results? Runs offline, no LLM.

    python tools/retrieval_eval.py               # full pipeline, recall@1 and @5 overall and by source kind
    python tools/retrieval_eval.py --ablate      # also each retrieval feature switched off, to measure what it adds

Test set: eval/retrieval.jsonl (questions in our own words, each with the file and clause that decide it),
plus every scenario in scenarios/key.jsonl that names a file and clause ("cite").
"""
from __future__ import annotations
import argparse, json, os, sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.rag import retrieve  # noqa: E402


def load_set():
    items = [json.loads(l) for l in open(ROOT / "eval/retrieval.jsonl", encoding="utf-8") if l.strip()]
    qs = {json.loads(l)["id"]: json.loads(l) for l in open(ROOT / "scenarios/questions.jsonl", encoding="utf-8") if l.strip()}
    for l in open(ROOT / "scenarios/key.jsonl", encoding="utf-8"):
        k = json.loads(l)
        cite = k["expect"].get("cite")
        q = qs.get(k["id"])
        if not cite or not q or k["expect"].get("refused"):
            continue
        items.append({"id": k["id"], "q": q["question"], "role": q["user"]["role"],
                      "any": [[c[0], c[1] if len(c) > 1 else ""] for c in cite], "kind": "scenario"})
    return items


def hit(doc, it):
    pairs = it.get("any") or [[it["file"], it["loc"]]]
    return any(f in doc["file"] and loc.lower() in (doc["locator"] + " " + doc["source"]).lower() for f, loc in pairs)


def run(items, **kw):
    per = defaultdict(lambda: [0, 0, 0])  # n, @1, @5
    miss = []
    for it in items:
        docs = retrieve.search(it["q"], it["role"], k=5, **kw)[:5]
        r1, r5 = bool(docs) and hit(docs[0], it), any(hit(d, it) for d in docs)
        for key in ("all", it["kind"]):
            per[key][0] += 1; per[key][1] += r1; per[key][2] += r5
        if not r5:
            miss.append(it["id"])
    return per, miss


def table(per):
    rows = ["| Source kind | Questions | Recall@1 | Recall@5 |", "|---|---|---|---|"]
    for k in ["all"] + sorted(x for x in per if x != "all"):
        n, a, b = per[k]
        rows.append(f"| {k} | {n} | {a/n:.0%} | {b/n:.0%} |")
    return "\n".join(rows)


def variant(name, items):
    """Switch one retrieval feature off and re-run."""
    saved_syn, saved_refs = dict(retrieve.SYN), retrieve.follow_refs
    kw = {}
    if name == "no_synonyms":
        retrieve.SYN.clear()
    elif name == "no_authority_boost":
        kw["boost_authority"] = False
    elif name == "no_cross_refs":
        retrieve.follow_refs = lambda ranked, role: ranked
    elif name == "bm25_only":
        os.environ["DENSE"] = "0"
    elif name == "no_record_prior":
        os.environ["RECORD_PRIOR"] = "0"
    elif name == "with_version_dedup":
        os.environ["DEDUP_VERSIONS"] = "1"
    elif name == "authority_boost_x7":
        retrieve.AUTHORITY_SCALE = 400
    elif name == "no_status_filter":
        kw["include_inactive"] = True
    retrieve.index.cache_clear()
    try:
        return run(items, **kw)
    finally:
        retrieve.SYN.clear(); retrieve.SYN.update(saved_syn); retrieve.follow_refs = saved_refs
        retrieve.AUTHORITY_SCALE = float(os.environ.get("AUTHORITY_SCALE", 3000))
        for e in ("DENSE", "RECORD_PRIOR", "DEDUP_VERSIONS"):
            os.environ.pop(e, None)
        retrieve.index.cache_clear()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ablate", action="store_true")
    a = ap.parse_args()
    items = load_set()
    per, miss = run(items)
    print(f"Retrieval test set: {len(items)} questions\n")
    print(table(per))
    print(f"\nMissed at 5: {', '.join(miss) or 'none'}")
    if a.ablate:
        print("\n| Variant | Recall@1 | Recall@5 |\n|---|---|---|")
        n, r1, r5 = per["all"]
        print(f"| full pipeline | {r1/n:.0%} | {r5/n:.0%} |")
        for v in ("bm25_only", "with_version_dedup", "authority_boost_x7", "no_record_prior", "no_synonyms", "no_authority_boost", "no_cross_refs", "no_status_filter"):
            p, _ = variant(v, items)
            n, r1, r5 = p["all"]
            print(f"| {v} | {r1/n:.0%} | {r5/n:.0%} |")


if __name__ == "__main__":
    main()
