# Lesson 4: agentic RAG

**After this lesson you can** say what makes a RAG system agentic, design a loop that cannot run away, and prove that it helps.

Files: [app/rag/checker.py](../../../app/rag/checker.py), [tools/aws/checker_test.py](../../../tools/aws/checker_test.py), [eval/checker.json](../../../eval/checker.json).

## 1. Why: plain RAG cannot notice its own mistakes

Plain RAG is a straight line: search, then write. If the search brought the wrong passages, or the writer added something, the answer goes out anyway, and it *sounds* just as sure.

**Agentic** means a model's output decides **what happens next**. Here that is one decision:

```
search → write → check ─ supported ──────────────→ send
                       ├ rewrite → write again ─┐
                       └ search → search, write ┴→ check → send, mark, or decline
```

It is not "several models". Two models in a fixed line is a pipeline. And it is not always better: every loop adds cost, time and new ways to fail. We loop only where a mistake is likely and costly, which is answers written from documents. Amounts, access and approvals stay in code, where there is nothing to check.

## 2. Build

### Four limits on the loop

| Limit | Ours | Without it |
|---|---|---|
| Steps | One retry | The two models argue for ever |
| Time | 24 seconds for everything, and no retry if under 5 remain | The browser gives up first |
| Money | Each rewrite counts towards the 16 written answers a day | One odd question empties the budget |
| Failure | Checker down: send the answer, marked "not checked" | A helper's outage becomes your outage |

### Choices worth defending

**A different model checks.** The writer is Claude and the checker is Amazon Nova. A model often repeats its own mistakes when it checks itself.

**The checker writes its own short answer first.** Then it judges the draft. This order matters, because a model writes from left to right: once it has written "supported", the reasons that follow will defend it.

**The writer may disagree.** It is told that the reviewer can be wrong. A checker that is always obeyed turns its false alarms into wrong answers.

### We measured three versions

The test set has 27 correct answers, written by the assistant, and 53 copies with a fault put in by hand: a wrong fact, an invented condition, a flipped yes or no, or an answer to another question.

| Version | Faulty caught, of 53 | Correct accepted, of 27 | Time |
|---|---|---|---|
| A. List every fact, then judge | 49 | 21 | about 8 s |
| **B. Report only what is wrong** | **49** | **22** | **0.8 s** |
| C. Version B, then ask it to confirm each objection | 33 | 26 | longer |

Version C sounds clever and is the worst at the job: asked "are you sure?", the model backed down from true objections. Without the test set, we would have shipped it.

Two words for interviews. **Recall** is the share of faulty answers caught (49 of 53, 92%). The **false alarm rate** is the share of correct answers questioned (5 of 27, 19%). Moving one usually moves the other.

**Be honest about the limits.** I wrote the faults, and real mistakes are subtler. 80 answers is a small set. And this measures the checker alone. So we then asked 21 rule questions of the whole loop on staging: 20 right, in 4 to 9 seconds. The one miss was a *correct* answer that was withheld, on an objection that named no error. We changed the rule: no named error, no withholding.

## 3. See it

1. Ask "Is damage while driving drunk covered?". Look for the tag *checked against the sources*, then open *How this answer was reached*.
2. Ask "How much will be paid on claim CL-26-0004802?" as a claims executive. There is no such tag. Why not?
3. Open **CloudWatch → Dashboards → claims-assistant-staging** and find the checker panel.

## 4. Break it

Run `python tools/aws/checker_test.py`. In `checker.py`, remove the instruction that the reviewer can be wrong, and run it again. It still passes. What does that tell you about tests with stand-in models, and which test would notice?

## 5. Explain it back

1. An interviewer says "add an agent framework". When would you agree, and what does this loop have that a framework would not give you?
2. The checker questions 1 correct answer in 5. Is that good enough to go live? What would you need to know?
3. How would you find out, in production, that the checker has become worse?

<details>
<summary>Hints</summary>

1. Frameworks help with many steps, pauses for a person and resuming after a crash. Our loop is about 40 lines with one branch. The limits are ours to design either way.
2. Ask what a false alarm costs (a rewrite, a few seconds, perhaps a mark) against what a missed fault costs (a wrong answer on cover).
3. The dashboard shows the mix of results. A jump in *unsure* or *not checked* is a signal. Then sample real answers, and re-run the test set on each release, which the staging tests do.

</details>
