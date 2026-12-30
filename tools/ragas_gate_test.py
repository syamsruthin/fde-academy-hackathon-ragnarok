"""The pass or block decision of the Ragas gate, with made-up scores. No model calls: python tools/ragas_gate_test.py"""
import copy, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from ragas_eval import MARGINS, METRICS, compare

base = {"judge": "j", "questions": "q", "means": {m: 0.8 for m in METRICS}, "margins": MARGINS, "declined": {"N01": True, "N02": False}}


def run(change):
    now = copy.deepcopy(base)
    change(now)
    return compare(now, base)


assert run(lambda n: None) == []
for m in METRICS:
    assert run(lambda n: n["means"].update({m: 0.8 - MARGINS[m] + 0.001})) == [], m          # within the margin
    assert len(run(lambda n: n["means"].update({m: 0.8 - MARGINS[m] - 0.001}))) == 1, m      # below it
    assert run(lambda n: n["means"].update({m: 1.0})) == [], m                               # better is never blocked
    assert run(lambda n: n["means"].pop(m)), m                                               # a missing score blocks
assert run(lambda n: n["declined"].update(N01=False))                                        # it started to make an answer up
assert run(lambda n: n.update(questions="other")) and run(lambda n: n.update(judge="other"))
print("ragas gate: all checks passed")
