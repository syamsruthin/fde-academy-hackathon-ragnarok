# Part 4. My own remarks (7:30 to 9:15)

Goal: speak for yourself, not from slides. Look at the camera, or at nothing in particular. A plain screen is fine: keep `DECISIONS.md` or the architecture diagram (`video/architecture.svg`) open in the background.

The points are drawn from DecisionLog entries, so every claim can be checked. Pick the wording that sounds like you; you don't need to read this word for word.

---

## 7:30 to 8:15 | Trade-offs, and would I make them again

**On screen:** `DECISIONS.md` (or `DecisionLog.md` rows D-004, D-016, D-029/D-034, D-036).

**Script:**
> "My three biggest decisions.
> **One: code decides amounts and access, not the LLM** (D-004 and D-007). The payout follows clause C8 in Python, and scope is checked before any data is fetched. I gave up flexibility: every new kind of question needs a handler, and the router is a set of word patterns I had to widen when reworded questions failed. But it gives exact rupees, 815 of 815 claims matched, and it scores 110 even with the LLM switched off. I'd do it again, every time.
> **Two: the LLM is only a fallback, and a paid one only where I measured it helped** (D-036). I compared Sonnet 5.5 against Haiku, Gemini Flash and DeepSeek on the same questions, and Sonnet won on new questions. For example, it answered the basement-flood question from clause C1 where the free model declined. It costs money per uncached answer, but all of tonight's testing was well under a dollar. Yes, I'd make that call again.
> **Three: pre-build the corpus and commit it** (D-029 and D-034). OCR, Whisper and embeddings run once, offline. The deployed function holds only four libraries and starts in a second. What I gave up is that a brand-new data folder needs the heavy ingest run first; on Vercel it can't re-OCR by itself. For a hackathon, yes, I'd do it again. For production I'd move ingest into a pipeline, which I'll come back to.
> A smaller one I'm glad of: below 45% OCR confidence we say a document is unreadable instead of letting a vision model guess (D-016). That costs an answer now and then, but a confident wrong answer about a claim is worse."

---

## 8:15 to 8:40 | What's weak today, and how I'd fix it

**Script:**
> "What's weak:
> - **Recall at 1 is 57%.** The right clause is usually in the top 5 but not always first, and the two Nil Depreciation questions still miss. The fix is a cross-encoder reranker on the top 20.
> - **The router is keyword patterns.** It's robust on my 95 robustness questions, but a phrasing I never thought of can still route wrongly. I'd add an LLM intent classifier with the patterns as a check.
> - **Conversation memory is kept in server memory.** On Vercel a cold start can drop it, and the assistant asks 'which claim?' again. It should live in a small store keyed by user and conversation.
> - **Observability is thin.** There's no per-request log of latency, the model used, whether it fell back, or errors. I'd add one JSON line per request with no question text, so no personal data.
> - **Some transcripts were reviewed by hand** in `corpus/reviewed`. That's right for tonight, but a real system needs a review queue for every new scan.
> - **Voice works only in Chrome and Edge**, because it uses the browser's speech API.
> - I also spotted one small live bug: asking about the planted circular shows a bare 'NOT_FOUND' instead of the normal sentence. It leaks nothing, and it's a one-line fix."

---

## 8:40 to 9:05 | Future scope: one more week, then a real insurer

**Script:**
> "With one more week: the reranker, LLM intent routing, persistent conversations, request logging, and the scorer plus all my test sets running in CI on every pull request, so nothing merges that drops a point.
> To run this for a real insurer it needs five more things:
> - **Accuracy checks:** a golden set owned by the claims team, re-run on every release and every new circular.
> - **Monitoring:** refusal rate, not-found rate, latency, model fallbacks and cost per answer on a dashboard, with alerts.
> - **Cost:** most answers are deterministic and cost nothing. The LLM path is cached, and I'd track rupees per thousand questions.
> - **Security:** a real sign-in, like SSO for staff and OTP for customers, instead of trusting an id. An audit log of who saw which claim, a penetration test of the access matrix, and data handling under India's DPDP Act.
> - **Review by people:** the assistant never approves or pays. Every amount goes to a person before payment, and low-confidence or unreadable documents go to a review queue."

---

## 9:05 to 9:15 | What I learned

**Script:**
> "What I learned tonight: in a data room built with traps, reading what your tools read matters more than which model you pick. The biggest risk was a comment in a README telling my coding agent what to do. And writing my own test sets, beyond the scorer, found real bugs the scorer never would, like 309 wrong-claim answers under load. Thanks for watching."

**Stop recording here.** The target is about 9:15; the hard stop is 10:00.

---

## If you're short of time

Cut, in this order:
1. Part 3's optional C4 decline.
2. The "smaller one" in the trade-offs.
3. Two of the weak points (keep recall at 1 and observability).

## If you're asked follow-ups

- **Why not let the LLM write SQL?** A leak fails a scenario outright, and SQL templates with scope applied first can't leak (D-007).
- **Why Vercel?** It was my choice (D-028): simplest free hosting for a Python function. Cloud Run with the Dockerfile is the fallback, and its steps are in `docs/DEPLOY.md`.
- **Team-size rule:** solo, so it doesn't apply. The organiser question about a team of five (D-011) was never needed.
