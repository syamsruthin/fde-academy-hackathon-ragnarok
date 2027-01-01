"""What the answer checker's verdicts lead to, with stand-in models. No AWS account or key needed.

  python tools/aws/checker_test.py
"""
import json, os, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.update(CHECKER="1", MODEL_FIRST="0", LLM_CACHE="/nonexistent", LLM_CHAIN="bedrock|writer|NONE", EMBED_BACKEND="none")
from app.rag import llm, pipeline
bad, USER, Q = [], {"id": "ST-003", "role": "claims_executive"}, "Is damage while driving drunk covered?"
GOOD, WRONG = "No. Driving under the influence is excluded (clause E2).\n\nVALUE: no\nSOURCE: 1", "Yes. It is covered.\n\nVALUE: yes\nSOURCE: 1"


def run(name, drafts, verdicts, want_state, want_value, deadline=None):
    drafts, verdicts, seen = list(drafts), list(verdicts), []

    def fake(model, system, user, max_tokens):
        if model == "writer":
            seen.append(user); return drafts.pop(0)
        v = verdicts.pop(0)
        if v is None:
            raise TimeoutError
        return json.dumps({"errors": [] if v in ("supported", "vague") else ["clause E2 says no"], "verdict": "search" if v == "vague" else v, "search": "alcohol exclusion" if v == "search" else ""})
    llm.bedrock = fake; llm._mem.clear()
    t = llm.DEADLINE.set(time.time() + deadline) if deadline else None
    r = pipeline.ask(Q, USER, None, with_trace=True)
    if t: llm.DEADLINE.reset(t)
    ok = r["trace"].get("checked") == want_state and r["value"] == want_value and not drafts and not verdicts
    print("PASS" if ok else "FAIL", name, "" if ok else (r["trace"].get("checked"), r["value"], r["answer"][:120], drafts, verdicts))
    if not ok: bad.append(name)
    return r, seen


run("supported: sent out", [GOOD], ["supported"], "confirmed", "no")
r, seen = run("faulty: rewritten once and confirmed", [WRONG, GOOD], ["rewrite", "supported"], "corrected", "no")
ok = "clause E2 says no" in seen[1]; print("PASS" if ok else "FAIL", "the writer is told the objection"); ok or bad.append("objection")
r, seen = run("search: looks again, then writes", [WRONG, GOOD], ["search", "supported"], "corrected", "no")
ok = len(seen[1]) > len(seen[0]) and any(s["name"] == "Search again" for s in r["trace"]["steps"]); print("PASS" if ok else "FAIL", "the second search adds passages"); ok or bad.append("search")
r, _ = run("two different answers, neither confirmed: no answer", [WRONG, GOOD], ["rewrite", "rewrite"], "not_confirmed", None)
ok = "couldn't confirm" in r["answer"] and r["sources"]; print("PASS" if ok else "FAIL", "it says so and gives the closest sources"); ok or bad.append("withheld")
run("same answer twice, checker still objects: marked", [GOOD, GOOD], ["rewrite", "rewrite"], "unsure", "no")
run("checker has doubts but names no error: marked", [WRONG, GOOD], ["rewrite", "vague"], "unsure", "no")
run("checker down: marked as not checked", [GOOD], [None], "not_checked", "no")
run("no time left: no second round", [GOOD], ["rewrite"], "unsure", "no", deadline=4)
os.environ["CHECKER"] = "0"
run("switched off: as before", [GOOD], [], None, "no")
print(f"{len(bad)} failed" if bad else "all passed"); sys.exit(bool(bad))
