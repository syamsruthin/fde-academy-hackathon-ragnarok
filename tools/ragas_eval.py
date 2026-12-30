"""Ragas evaluation of the document answers, and the gate that stops a deploy when the scores drop.

Each question in eval/ragas/questions.jsonl goes through the real pipeline (the code behind POST /ask). Ragas then scores the
answer, the passages it was written from, and a reference answer taken by hand from LaneSure's documents:

  faithfulness         is every statement in the answer supported by the passages?
  answer_relevancy     does the answer address the question?
  context_precision    are the useful passages ranked first?
  context_recall       do the passages hold everything the reference answer needs?
  answer_correctness   does the answer state the same facts as the reference?

Questions the documents do not answer are checked without a judge: the assistant must say so.

Model replies are kept in eval/ragas/*_cache.jsonl, keyed by the exact prompt. A change to the code, prompts or documents is
paid for and scored again only where it changes what a model is sent, so an unchanged build costs nothing and scores the same.

  pip install -r eval/ragas/requirements.txt
  python tools/ragas_eval.py                      run, write eval/ragas/REPORT.md
  python tools/ragas_eval.py --gate               exit 1 if a score is below eval/ragas/baseline.json by more than its margin
  python tools/ragas_eval.py --update-baseline    accept the current scores as the new baseline
  python tools/ragas_eval.py --fresh              ask every model again, to measure how much the scores move by themselves

Exit codes: 0 pass, 1 scores dropped, 2 could not be measured (no key, model outage, credit used up).
"""
import argparse, asyncio, hashlib, json, math, os, re, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

os.environ.setdefault("RAGAS_DO_NOT_TRACK", "true")          # no usage reports to third parties
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
DIR = ROOT / "eval" / "ragas"
METRICS = ["faithfulness", "answer_relevancy", "context_precision", "context_recall", "answer_correctness"]
# A judge from another family than the Claude models that write the answers, so no model marks its own work
JUDGE = os.environ.get("RAGAS_JUDGE", "openai/gpt-6-luna")
EMBED = "openai/text-embedding-3-small"
BASE_URL = "https://openrouter.ai/api/v1"
# How far a mean may fall before the deploy is blocked: about 3 times the movement between repeat runs with nothing changed
MARGINS = {"faithfulness": 0.04, "answer_relevancy": 0.06, "context_precision": 0.04, "context_recall": 0.05, "answer_correctness": 0.09}
# The app's own prompt tells the model this, so an answer that says it is not making it up
PRECEDENCE = "The policy wording prevails over the manual, the SOP, bulletins, the FAQ and the brochure."
spent = {"judge": 0.0, "judge_calls": 0, "judge_cached": 0}


class CannotMeasure(Exception):
    pass


# ---------------- the assistant's answers ----------------
def answers(questions: list[dict], fresh: bool) -> list[dict]:
    from app.rag import llm, pipeline, trace
    from app.rag.corpus import chunks
    llm._load()                                              # the committed cache the live app uses
    llm.CACHE = Path(os.devnull) if fresh else DIR / "app_cache.jsonl"      # new replies go to the evaluation's own file
    if not fresh and llm.CACHE.exists():
        for line in open(llm.CACHE, encoding="utf-8"):
            r = json.loads(line)
            llm._mem.setdefault(r["k"], r["v"])
    here, shown, complete = threading.local(), trace.passages, llm.complete

    def capture(hits, role):                                 # the full passages, not the short snippets in the trace
        here.hits = list(hits)
        return shown(hits, role)

    def listen(system, user, *a, **kw):                      # the note after the passages: which wording governs, and why
        m = re.search(r"The policy wording that governs this question is version \d+ \(.*?\)\.", user)
        here.note = m.group(0) if m else here.note
        return complete(system, user, *a, **kw)
    trace.passages, llm.complete = capture, listen
    by_source = {c["source"]: c for c in chunks()}

    def one(q):
        here.hits, here.note = [], ""
        t0 = time.time()
        user = {"id": {"customer": "CU-11738", "claims_executive": "ST-003", "claims_manager": "ST-031"}[q["role"]], "role": q["role"]}
        out = pipeline.ask(q["question"], user, None, with_trace=True)
        path = out["trace"]
        hits = here.hits or [by_source[s] for s in out["sources"] if s in by_source]
        texts = [f"{h['source']} (heading \"{h['heading']}\", status {h['status']})\n{h['text'][:1500]}" for h in hits]
        return {**q, "answer": out["answer"], "value": out["value"], "refused": out["refused"], "contexts": texts, "given": (here.note + " " + PRECEDENCE).strip(),
                "sources": out["sources"], "searched": bool(here.hits), "written_by": path["written_by"],
                "read_by": path["read_by"], "ms": round((time.time() - t0) * 1000)}
    try:
        with ThreadPoolExecutor(6) as ex:
            rows = list(ex.map(one, questions))
    finally:
        trace.passages, llm.complete = shown, complete
    # With every model down the app falls back to patterns and excerpts. That is an outage, not a drop in quality.
    down = [r["id"] for r in rows if r["read_by"] == "patterns" or (r["searched"] and r["written_by"] != "model" and r["value"] != "not_found")]
    if down:
        raise CannotMeasure(f"no model answered for {', '.join(down)}")
    return rows


# ---------------- the judge ----------------
class Store:
    def __init__(self, path: Path, fresh=False):
        self.path, self.fresh, self.mem, self.used = path, fresh, {}, set()
        if path.exists() and not fresh:
            for line in open(path, encoding="utf-8"):
                r = json.loads(line)
                self.mem[r["k"]] = r["v"]

    def prune(self):                                         # drop replies the current scores no longer use
        if not self.fresh:
            self.path.write_text("".join(json.dumps({"k": k, "v": v}, ensure_ascii=False) + "\n" for k, v in self.mem.items() if k in self.used), encoding="utf-8")

    def put(self, k, v):
        self.mem[k] = v
        if not self.fresh:
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(json.dumps({"k": k, "v": v}, ensure_ascii=False) + "\n")


def scorers(fresh: bool):
    from openai import AsyncOpenAI
    from ragas.embeddings.base import BaseRagasEmbedding
    from ragas.llms import llm_factory
    from ragas.llms.base import InstructorBaseRagasLLM
    from ragas.metrics.collections import AnswerCorrectness, AnswerRelevancy, ContextPrecision, ContextRecall, Faithfulness
    client = AsyncOpenAI(base_url=BASE_URL, api_key=os.environ["OPENROUTER_API_KEY"], timeout=60, max_retries=3)
    inner = llm_factory(JUDGE, provider="openai", client=client, max_tokens=6000,
                        extra_body={"reasoning": {"effort": "low"}, "usage": {"include": True}})
    store, vecs, limit = Store(DIR / "judge_cache.jsonl", fresh), {}, asyncio.Semaphore(24)

    def key(*parts):
        return hashlib.sha256(json.dumps(parts, ensure_ascii=False).encode()).hexdigest()

    class Judge(InstructorBaseRagasLLM):
        def generate(self, prompt, response_model):
            raise NotImplementedError("async only")

        async def agenerate(self, prompt, response_model):
            k = key(JUDGE, response_model.__name__, prompt)
            store.used.add(k)
            if k in store.mem:
                spent["judge_cached"] += 1
                return response_model.model_validate(store.mem[k])
            async with limit:
                out = await inner.agenerate(prompt, response_model)
            use = getattr(getattr(out, "_raw_response", None), "usage", None)
            spent["judge"] += float(getattr(use, "cost", 0) or 0)
            spent["judge_calls"] += 1
            store.put(k, out.model_dump(mode="json"))
            return out

    class Embedder(BaseRagasEmbedding):
        def embed_text(self, text, **kw):
            raise NotImplementedError("async only")

        async def aembed_text(self, text, **kw):
            if text not in vecs:
                async with limit:
                    vecs[text] = (await client.embeddings.create(model=EMBED, input=text)).data[0].embedding
            return vecs[text]

        async def aembed_texts(self, texts, **kw):
            return [await self.aembed_text(t) for t in texts]

    j, e = Judge(), Embedder()
    return store, {
        "faithfulness": lambda r, m=Faithfulness(llm=j): m.ascore(user_input=r["question"], response=r["answer"], retrieved_contexts=[r["given"]] + r["contexts"]),
        "answer_relevancy": lambda r, m=AnswerRelevancy(llm=j, embeddings=e, strictness=1): m.ascore(user_input=r["question"], response=r["answer"]),
        "context_precision": lambda r, m=ContextPrecision(llm=j): m.ascore(user_input=r["question"], reference=r["reference"], retrieved_contexts=r["contexts"]),
        "context_recall": lambda r, m=ContextRecall(llm=j): m.ascore(user_input=r["question"], retrieved_contexts=r["contexts"], reference=r["reference"]),
        "answer_correctness": lambda r, m=AnswerCorrectness(llm=j, weights=[1.0, 0.0]): m.ascore(user_input=r["question"], response=r["answer"], reference=r["reference"]),
    }


async def judge(rows: list[dict], fresh: bool, prune: bool) -> None:
    store, fns = scorers(fresh)

    async def one(r, name):
        if name == "faithfulness" and r["value"] == "not_found":
            return math.nan                                  # "I won't guess" states nothing to check; correctness gives it 0
        if not r["contexts"] and name in ("faithfulness", "context_precision", "context_recall"):
            return 0.0                                       # an answer with nothing behind it
        return float((await fns[name](r)).value)
    jobs = [(r, m) for r in rows if r.get("answerable", True) for m in METRICS]
    done = await asyncio.gather(*(one(r, m) for r, m in jobs), return_exceptions=True)
    for (r, m), v in zip(jobs, done):
        if isinstance(v, Exception):
            print(f"  {r['id']} {m}: {type(v).__name__} {str(v)[:200]}")
            v = math.nan
        r.setdefault("scores", {})[m] = None if math.isnan(v) else round(v, 4)
    if prune:
        store.prune()
    lost = sum(1 for r, m in jobs if r["scores"][m] is None and not (m == "faithfulness" and r["value"] == "not_found"))
    if lost > 0.03 * len(jobs):
        raise CannotMeasure(f"the judge gave no score {lost} times out of {len(jobs)}")


# ---------------- the result ----------------
def summary(rows: list[dict]) -> dict:
    known = [r for r in rows if r.get("answerable", True)]
    mean = {m: round(sum(v) / len(v), 4) for m in METRICS if (v := [r["scores"][m] for r in known if r["scores"][m] is not None])}
    return {"judge": JUDGE, "questions": hashlib.sha256((DIR / "questions.jsonl").read_bytes().replace(b"\r\n", b"\n")).hexdigest()[:16],
            "means": mean, "declined": {r["id"]: r["value"] == "not_found" or r["refused"] for r in rows if not r.get("answerable", True)},
            "per_question": {r["id"]: r["scores"] for r in known}}


def compare(now: dict, base: dict) -> list[str]:
    """Reasons to block; empty means the scores held."""
    if now["judge"] != base["judge"] or now["questions"] != base["questions"]:
        return ["The questions or the judge changed, so the scores can't be compared. Run with --update-baseline and commit the result."]
    bad = []
    for m in METRICS:
        floor = base["means"][m] - base["margins"][m]
        if now["means"].get(m, 0) < floor - 1e-9:
            bad.append(f"{m} is {now['means'].get(m, 0):.3f}; the baseline is {base['means'][m]:.3f} and the lowest allowed is {floor:.3f}")
    bad += [f"{i}: the documents have no answer, but the assistant gave one" for i, ok in now["declined"].items() if not ok and base["declined"].get(i, True)]
    return bad


def report(rows, now, base, bad) -> str:
    L = ["# Ragas scores", "", f"Judge: `{JUDGE}`. {len(now['per_question'])} questions the documents answer, {len(now['declined'])} they do not.", ""]
    L += ["| Metric | Score | Baseline | Lowest allowed |", "|---|---|---|---|"]
    for m in METRICS:
        b = base["means"][m] if base else None
        L.append(f"| {m} | {now['means'][m]:.3f} | " + (f"{b:.3f} | {b - base['margins'][m]:.3f} |" if base else "none | none |"))
    L += ["", f"Said it had no answer when the documents have none: {sum(now['declined'].values())} of {len(now['declined'])}.", ""]
    if base:
        L += ["**Blocked:** " + "; ".join(bad) if bad else "**Passed.**", ""]
    L += ["| Id | Question | Faithful | Relevant | Precision | Recall | Correct | Answered by |", "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        cells = [("n/a" if r["scores"][m] is None else f"{r['scores'][m]:.2f}") for m in METRICS] if "scores" in r else ["-"] * 5
        how = "search and model" if r["searched"] and r["written_by"] == "model" else "search, no answer" if r["searched"] else "code"
        L.append(f"| {r['id']} | {r['question']} | " + " | ".join(cells) + f" | {how} |")
    return "\n".join(L) + "\n"


def main() -> int:
    p = argparse.ArgumentParser()
    for f in ("--gate", "--update-baseline", "--fresh"):
        p.add_argument(f, action="store_true")
    p.add_argument("--out", default=str(DIR / "REPORT.md")); p.add_argument("--json", help="also write answers, passages and scores here")
    a = p.parse_args()
    t0 = time.time()
    if not os.environ.get("OPENROUTER_API_KEY"):
        raise CannotMeasure("OPENROUTER_API_KEY is not set")
    questions = [json.loads(l) for l in open(DIR / "questions.jsonl", encoding="utf-8") if l.strip()]
    rows = answers(questions, a.fresh)
    t1 = time.time()
    asyncio.run(judge(rows, a.fresh, a.update_baseline))
    now = summary(rows)
    bp = DIR / "baseline.json"
    base = json.loads(bp.read_text(encoding="utf-8")) if bp.exists() else None
    if a.update_baseline:
        base = {**now, "margins": MARGINS}
        bp.write_text(json.dumps(base, indent=1) + "\n", encoding="utf-8")
    bad = compare(now, base) if base else []
    text = report(rows, now, base, bad)
    Path(a.out).write_text(text, encoding="utf-8")
    if a.json:
        Path(a.json).write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    print(text.split("| Id |")[0])
    print(f"answers {t1 - t0:.0f}s, judging {time.time() - t1:.0f}s, {spent['judge_calls']} judge calls (${spent['judge']:.4f}), {spent['judge_cached']} from cache")
    if a.gate and not base:
        raise CannotMeasure("there is no eval/ragas/baseline.json to compare with")
    if bad and a.gate:
        print("RAGAS GATE: BLOCKED\n- " + "\n- ".join(bad))
        return 1
    if a.gate:
        print("RAGAS GATE: PASSED")
    return 0


if __name__ == "__main__":
    try:
        code = main()
    except CannotMeasure as e:
        print(f"RAGAS GATE: COULD NOT MEASURE: {e}")
        code = 2
    sys.exit(code)
