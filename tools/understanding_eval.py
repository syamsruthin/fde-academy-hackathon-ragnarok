"""Checks understanding of the question: free wording and Hinglish (route), follow-ups (memory) and linked rules (chain).

  eval/understanding_dev.jsonl  used while building; code may be tuned against it
  eval/unseen.jsonl             written before the code, never tuned against; report its score as it is

value: a regex the whole short answer must match. must: a regex the answer must contain. refused: expected flag.
Questions with the same conv are one conversation and run in order.

  python tools/understanding_eval.py --file eval/unseen.jsonl [--out eval/UNSEEN.md]
"""
import argparse, json, re, sys, time
from concurrent.futures import ThreadPoolExecutor
from collections import defaultdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.rag import pipeline


def check(t, r):
    if re.search(r"MC-2026/09", json.dumps(r)) or bool(r.get("refused")) != bool(t.get("refused", False)):
        return False
    if "value" in t:
        got = str(r.get("value")).replace("₹", "").strip().rstrip(".")
        if not re.fullmatch(t["value"], got, re.I):
            return False
    return "must" not in t or bool(re.search(t["must"], r.get("answer") or "", re.I | re.S))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--file", default="eval/understanding_dev.jsonl"); p.add_argument("--out"); p.add_argument("--note", default="")
    a = p.parse_args()
    by, run = defaultdict(lambda: [0, 0]), str(time.time())
    tests = [json.loads(l) for l in open(a.file, encoding="utf-8")]
    talks = defaultdict(list)                       # one conversation runs in order; separate ones run side by side
    for t in tests:
        talks[t["conv"] or t["id"]].append(t)

    def talk(ts):
        out = []
        for t in ts:
            t0 = time.time()
            r = pipeline.ask(t["question"], {"id": t["user_id"], "role": t["role"]}, t["conv"] and t["conv"] + run)
            out.append((t, r, int((time.time() - t0) * 1000), check(t, r)))
        return out
    with ThreadPoolExecutor(8) as ex:
        rows = sorted((x for o in ex.map(talk, talks.values()) for x in o), key=lambda x: x[0]["id"])
    for t, r, ms, good in rows:
        by[t["item"]][0] += good; by[t["item"]][1] += 1
        if not good:
            print(f"FAIL {t['id']} {t['question']}\n     want {t.get('value') or t.get('must') or 'refusal'} | got {r.get('value')!r} refused={r.get('refused')} | {(r.get('answer') or '')[:170]}")
    total = sum(g for *_, g in rows)
    ms = sorted(m for _, _, m, _ in rows)
    line = f"{total} of {len(rows)} correct (" + ", ".join(f"{k} {g}/{n}" for k, (g, n) in by.items()) + f"); median {ms[len(ms)//2]} ms, slowest {ms[-1]} ms"
    print(line)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(f"# {Path(a.file).stem}\n\n{line}.\n\n{a.note}\n\n| Id | Tests | Question | Value | Refused | ms | Result |\n|---|---|---|---|---|---|---|\n")
            for t, r, m, g in rows:
                f.write(f"| {t['id']} | {t['item']} | {t['question']} | {str(r.get('value')).replace('|', '/')} | {r.get('refused')} | {m} | {'pass' if g else 'FAIL'} |\n")


if __name__ == "__main__":
    main()
