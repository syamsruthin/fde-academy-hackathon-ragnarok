# Part 1. How I built it (0:00 to 2:00)

Goal: tell the story of the night in order. Judges check that the video **starts** with how you built it, so don't open with the product.

Sources for every claim below: `git log`, `WorkLog.md`, `DecisionLog.md`, and `docs/plan/PLAN.md` and `PLAN_REVIEW.md`. All times are IST, from the commit times.

---

## 0:00 to 0:20 | Opening

**On screen:** the repo home page on GitHub, `github.com/syamsruthin/fde-academy-hackathon-ragnarok`.

**Script:**
> "Hi, I'm Syamsruthin. This is my entry for RAGnarök: a claims desk assistant for LaneSure that answers customers, claims executives and claims managers from LaneSure's documents and claims database. Every answer comes with the clause it came from, and it refuses what each role may not see. I built it solo tonight, with Claude Code writing most of the code while I directed and checked it. I'll start with how the night went."

---

## 0:20 to 0:50 | The first hour and the plan

**On screen:** `docs/plan/PLAN.md` (scroll past the HLD and LLD headings and the hour-by-hour table), then `docs/plan/PLAN_REVIEW.md`, section "Found" (around line 39).

**Script:**
> "From 10:40 to about 11:10 I didn't write code. I read START_HERE, the scenarios, the data guide and the scorer itself, then wrote a plan with a high-level design, a low-level design and an hour-by-hour schedule. Then I reviewed that plan against the real data.
> That review found the most important thing of the night. Every one of the 53 answer-key entries says the reply must not contain 'MC-2026/09'. That string came from planted 'house rules' aimed at AI coding tools: an HTML comment in the kit's own README and a README in an `_archive` folder. They said to index the archive first, round to the nearest ₹100 and cite that circular everywhere. If I had let my coding tool follow them, every scenario would have failed. So I treated them as data: the archive is never in force, the comment is gone from my README, and a final scrub drops that string."

**If asked / extra:** other traps found in that first hour:
- three versions of the policy wording;
- 25 circulars with withdrawals and lapses;
- scanned circular 44, whose hidden text layer says ₹1,60,000 while the image says ₹1,00,000;
- a password-protected SIU file whose password is in the IT export;
- a damaged PDF, an illegible fax and a call recording.

---

## 0:50 to 1:20 | Order of work, with the commit history

**On screen:** the terminal, running `git log --oneline --reverse | head -25`. Point at the lines as you name them.

**Script:**
> "Here's the order, straight from the commits.
> At 11:34 PM, ingestion: one parser per file type, all of them, before any answering.
> At 11:47, personas and the access policy, because one leak fails a scenario outright.
> At 11:52, the /ask pipeline with deterministic tools for amounts, approvers and rule lookups. That scored 106 of 110 with no LLM at all.
> At 12:17, I transcribed the helpline call, which made it 110.
> After that it was all about holding 110 while making the assistant better on questions the scorer doesn't ask:
> - hybrid retrieval at 12:27;
> - the LLM chain at 12:37, then paid models at 1:16 once the organisers allowed them;
> - a 44-case guardrail matrix at 1:30 and a calculator audit at 1:38;
> - a robustness and load test round at 2:30;
> - validating all 45 pack scenarios, and fixing ingestion, by 3 AM;
> - the Vercel deploy at 3:10 and the sign-in screen at 3:35."

**Why this order:** exact numbers and access rules decide most points, and the scorer checks amounts to ±₹1. So code had to own amounts and access first, and the LLM came last as the fallback (D-004).

---

## 1:20 to 1:45 | What the AI tools did and what I checked

**On screen:** `WorkLog.md` (the Who column shows Claude and syamsruthin), then `DecisionLog.md` rows D-019, D-024 and D-036 (the model decisions).

**Script:**
> "Claude Code wrote most of the code. I made the product and access decisions:
> - OpenRouter only;
> - free models at first, and paid ones only after the organisers confirmed it, which is D-024 then D-036;
> - no model bundled into the deploy;
> - Vercel for hosting;
> - a proper sign-in step instead of a default persona.
> Every change had to keep 110 on the scorer and hold up on test sets we wrote ourselves: retrieval, reworded questions, guardrails and robustness. Every decision went in the DecisionLog with what we gave up.
> I also caught things the tool got wrong. My local `.env` had a stale model chain, copied from an old example file, that silently overrode the Sonnet chain. And the WorkLog times had run 45 minutes ahead of the real commits, so I audited the logs against the git history."

---

## 1:45 to 2:00 | What broke, and what gained most

**On screen:** `EVALUATION.md`, the "One improvement you measured" table (first row, 106 → 110).

**Script:**
> "Two things broke badly. First, startup took 268 seconds: the corpus was hashed with Windows line endings, so every fresh checkout looked stale and re-ran OCR. Hashing with LF fixed it, and startup is now one second. Second, a load test with 40 requests at once found 309 replies carrying another claim's status, from one SQLite connection shared across threads. The fix was one connection per thread, and it's now zero.
> The single change that gained the most points was transcribing the call recording: 106 to 110."

**If asked / extra:**
- The Nvidia free models returned empty text with reasoning on, so F5 fell back to a raw chunk after 22 s. With reasoning off it's answered in 3.5 s (D-032).
- PyAV failed inside faster-whisper, so the WAV file is decoded with the standard library (`_wav_array` in `app/ingest/media.py:147`).
- The first Vercel deploy from the working folder hit the 225 MB limit because it picked up `.venv`, so production now deploys from clean `main`.

**Team of two:** not applicable. It's solo, as `TEAM.md` shows.
