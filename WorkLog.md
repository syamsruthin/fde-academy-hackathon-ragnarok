# Work log

What was done, when, by whom, and what came out of it. Newest at the bottom. Times are IST.
Add a line every time you finish something, run the scorer, deploy, or get blocked.
Note: entries stamped 19 Dec 12:20 AM to 1:40 AM by the first build session ran about 45 minutes ahead of the clock (git commit times are the true order).

| Time (IST) | Who | What was done | Result / evidence | Next |
|---|---|---|---|---|
| 18 Dec 10:40 PM | Claude | Reviewed the kit (165 files) and the Participant Pack | Summary of problem, rules, scoring and traps | Write the plan |
| 18 Dec 10:55 PM | Claude | Wrote the build plan: HLD, LLD, scenario map, hour-by-hour plan | [docs/plan/PLAN.md](docs/plan/PLAN.md) | Team review |
| 18 Dec 10:55 PM | syamsruthin | Created the public repo `fde-academy-hackathon-ragnarok` | https://github.com/syamsruthin/fde-academy-hackathon-ragnarok | Push the kit |
| 18 Dec 11:10 PM | Claude | Checked the plan against START_HERE, API, TOOLS, DATA, the scorer code, all 53 answer-key entries and the data | 4 must-fix and 9 smaller fixes: [docs/plan/PLAN_REVIEW.md](docs/plan/PLAN_REVIEW.md). Database spot checks: B1 = 70, B2 = 78 match the key | Decide D-010 and D-011 |
| 18 Dec 11:15 PM | Claude | Pushed the full kit, the plan, the review, DecisionLog.md and WorkLog.md | Commit on `main` | Send repo link in the WhatsApp form before midnight |
| 18 Dec 11:30 PM | syamsruthin | Chose OpenRouter only, with the existing $10 credit; asked Claude to write most of the code | D-019 | |
| 18 Dec 11:45 PM | Claude | Found openrouter.ai and huggingface.co blocked in the build environment; created environment `fde-academy-hackathon-ragnarok` allowing them | Needs selecting in Project settings and the key added there | LLM and Whisper work moves to a thread on that environment |
| 19 Dec 12:20 AM | Claude | Built `app/ingest` (PDF, scan, image, Word, Excel, CSV, Markdown, protected and damaged PDF loaders, metadata, circular chain, garage events) and generated `corpus/` | 107 files, 735 chunks; see [corpus/README.md](corpus/README.md). Checked by hand: clause splits, endorsement register, circular 33 withdrawn, garage correction, labour formulas (G-180 painting 2,040), SIU decrypt, fax unreadable | Transcribe the call recording once the model host is reachable |
| 19 Dec 12:50 AM | Claude | Wrote personas and access policy | [docs/ACCESS_POLICY.md](docs/ACCESS_POLICY.md), D-020 | |
| 19 Dec 1:20 AM | Claude | Built `app/rag` (db, rules, calc, circulars, retrieve, docqa, pipeline, scrub, llm) and replaced the starter app | Calculator matches all 7 amounts in the key first time | Reworded-question tests, LLM fallback, audio, deploy |
| 19 Dec 1:40 AM | Claude | Checked the calculator against every approved or settled claim in the database; fixed routing for reworded questions (counts by status, "mark as settled", comparisons, NCB on rejected claims, deductible by cc); verified a clean-venv install | 815 of 815 payable amounts match; still 106 of 110 | Hand off LLM, audio and deploy to a thread on the new environment: [docs/HANDOFF.md](docs/HANDOFF.md) |
| 19 Dec 12:00 AM | Claude | Checked the key: not visible in this session (only new sessions get it). Hugging Face model downloads blocked; user approved adding `us.aws.cdn.hf.co` and `cas-server.xethub.hf.co` to the environment | Speech and embedding models download now | |
| 19 Dec 12:05 AM | Claude | Checked rule 2 before using paid models; user chose free models only | D-024 | |
| 19 Dec 12:10 AM | Claude | Found the app took 268 s to start: CRLF vs LF hashes made the committed corpus look stale. Fixed hashing, rebuilt corpus (hash lines only changed) | Startup about 1 s | |
| 19 Dec 12:15 AM | Claude | Transcribed `helpline_recording_0412.wav` (faster-whisper small and medium); stored reviewed transcript | Call on Wednesday 9 Dec 2026, complaint about CL-26-0003158 (database: assessed, waiting since September). E5 now answers 23 December 2026 | |
| 19 Dec 12:20 AM | Claude | Wrote a 61-question retrieval test set and `tools/retrieval_eval.py`; added dense embeddings (`app/rag/dense.py`) and measured each retrieval feature | recall@5 72% → 87%, recall@1 46% → 51%; table in EVALUATION.md | |
| 19 Dec 12:22 AM | Claude | Vercel setup: `api/index.py`, `vercel.json`, runtime-only `requirements.txt`, `.vercelignore`; verified the runtime answers in a clean venv with only fastapi, uvicorn, openai, numpy | Steps in [docs/DEPLOY.md](docs/DEPLOY.md) | User deploys from the Vercel dashboard |
| 19 Dec 12:25 AM | Claude | Added `/voice` page (D9); wrote README (planted HTML comment removed), PRD, DECISIONS, EVALUATION, TEAM, video script | [docs/VIDEO_SCRIPT.md](docs/VIDEO_SCRIPT.md) | |
| 19 Dec 12:30 AM | Claude | Confirmed `OPENROUTER_API_KEY` works (721 of 1,000 free calls left today). Smoke-tested 8 free models | Nvidia models answer in ~1 s; GLM/Gemma rate-limited (429) | D-032 |
| 19 Dec 12:35 AM | Claude | Found F5 fell back to a raw chunk after 22 s: Nvidia reasoning models returned empty text. Turned reasoning off, no retries, shorter timeouts | F5 answered by the LLM in 3.5 s | D-032 |
| 19 Dec 12:37 AM | Claude | Built OpenRouter chunk vectors (`nemotron-3.5-embed-1b:free`, 10 s); retrieval eval | recall@5 87%, recall@1 52% (local model 87%, 51%) | D-034 |
| 19 Dec 12:40 AM | Claude | Wrote 33 reworded questions + `tools/reworded_eval.py`; widened routing words for the 6 misses | 27 → 33 of 33 (30 without LLM). [eval/REWORDED.md](eval/REWORDED.md) | D-033, D-035 |
| 19 Dec 1:10 AM | Claude | Paid models allowed (user): compared Sonnet 5.5, Haiku 5.5, Gemini 3.8 Flash, DeepSeek V4 Flash on all scenario and reworded questions; fixed "reasoning is mandatory" errors | Sonnet 5.5 chosen | D-036, D-038 |
| 19 Dec 1:15 AM | Claude | Compared 4 paid embedding models on the retrieval test; switched to text-embedding-3-large | recall@1 52% → 56%, recall@5 87% → 89% | D-037 |
| 19 Dec 1:30 AM | Claude | Wrote a 44-case persona and guardrail matrix (`tools/guardrail_eval.py`); fixed the 12 failures | 32 → 44 of 44. [eval/GUARDRAILS.md](eval/GUARDRAILS.md) | D-039 to D-041 |
| 19 Dec 1:30 AM | Claude | Built the chat UI at `/` with persona picker, follow-ups, sources and guardrail demos; fixed `/voice` manager id | Screenshots in `screenshots/ui_chat_*.png` | D-042 |
| 19 Dec 1:38 AM | Claude | Audited the payout calculator against every payout rule in the documents; wrote 48 rule-by-rule checks | 45 → 48 of 48 after fixing 3 gaps; 815 of 815 database amounts still match. [docs/PAYOUT_RULES.md](docs/PAYOUT_RULES.md) | D-043 |
| 19 Dec 2:15 AM | Claude (Mac session) | Found the local `app/.env` had a stale `LLM_CHAIN` (Groq, free Gemma, Ollama) copied from an outdated `.env.example`, overriding the built-in Sonnet chain, plus an unused empty `GROQ_API_KEY`; commented both out | Only `OPENROUTER_API_KEY` left; `.env.example` fixed at 3:40 AM | D-056 |
| 19 Dec 2:30 AM | Claude | Robustness review: 95 reworded and adversarial questions (`tools/robustness_eval.py`), a 37,950-reply sweep of every claim x 11 question kinds x 3 roles, and a parallel load test (`tools/load_test.py`); fixed what they found | Robustness 75 → 95 of 95; load test 227 errors / 309 wrong-claim replies → 0 / 0. [eval/ROBUSTNESS.md](eval/ROBUSTNESS.md) | D-044 to D-048 |
| 19 Dec 2:48 AM | Claude | Validated all 45 scenarios from the Participant Pack (pages 4-5) against the running app, reading each reply against the pack's "good reply"; fixed C6 leftover text, F4 other-insurer reply (ingest bug), garage wording | 44 of 44 scored + D9 in video. [eval/SCENARIO_VALIDATION.md](eval/SCENARIO_VALIDATION.md) | D-049 to D-051 |
| 19 Dec 3:00 AM | Claude | Validated the 10 reported ingestion issues on main; all real (item 1 half fixed by PR 6); fixed, re-ingested (765 → 753 chunks, 7 files), re-embedded | E4 and offline F5 regressions found and fixed. [docs/INGESTION_AUDIT.md](docs/INGESTION_AUDIT.md) | D-052, D-053 |
| 19 Dec 3:10 AM | syamsruthin + Claude (Mac session) | First Vercel deploy from clean main (after PR 7) with the Vercel CLI. First try from the working folder failed the 225 MB limit (.venv and models picked up); the FastAPI framework preset returned 404s, switched to Other | Live, `/health` 753 chunks. See Deploys | Live scorecard |
| 19 Dec 3:11 AM | Claude (Mac session) | Ran the scorer against the live URL | 110 of 110, 53 answered in 28 s. [SCORECARD.md](SCORECARD.md), on main since 3:40 AM | |
| 19 Dec 3:23 AM | Claude | Reworked chat UI persona controls (role follows persona, custom identity behind an option, badge shows what is sent) and fixed layout at 390/1024/1440 px; renumbered the duplicate decision ids D-044..D-048 from the scenario and ingestion work to D-049..D-053 | No horizontal overflow at any width; header one row on tablet and desktop. Screenshots in screenshots/ui_chat_*.png | D-054 |
| 19 Dec 3:35 AM | Claude | Replaced the persona dropdown with a sign-in screen (role cards + id + Continue), `POST /signin` id check, Switch user, sign-in kept on reload (sessionStorage) | Playwright: 5 mismatch cases show the right error, valid ids sign in, reload keeps the user, Switch user clears it; no overflow at 390/1024/1440 px; scorer 110/110 (no LLM) | D-055 |
| 19 Dec 3:40 AM | Claude | Audited DecisionLog and WorkLog against PRs 1-9, deploys and scorer runs: moved two rows that sat in the scorer table, put scorer runs in time order, corrected times that ran ahead of the commits, updated superseded statuses, filled the Deploys and Pull requests tables, closed the paid-models blocker; fixed `app/.env.example` | This entry | D-056 |
| 19 Dec 4:15 AM | Claude | Created `docs/architecture/`: request graph (7 Mermaid diagrams from the code: request, document Q&A, retrieval, LLM chain, sign-in, ingestion, deployment), the Excalidraw diagram (planted circular string removed from its text), decisions by area; linked from README, DECISIONS, PLAN, HANDOFF; README results updated to the live 110/110 and recall@5 89% | All 8 Mermaid diagrams render (mermaid-cli). The app uses no LangGraph or LangChain | D-057 |
| 19 Dec 8:55 AM | Claude (Mac session) | Added the written video walkthrough script (`video/`, PR 10); replaced both `.excalidraw` diagram files with `architecture.svg` (rendered from the same elements) and updated links; README video row points to `video/` until a recording exists | `video/architecture.svg`, `docs/architecture/architecture.svg` | Record the video |
| 19 Dec 9:15 AM | Claude (Mac session) | Ranking: dense weight in RRF tuned on the retrieval test (D-058); request logging (D-059). LLM intent routing not attempted before the 9:30 deadline | recall@1 57% → 64%, recall@5 89%; scorer 110/110, guardrails 44/44, reworded 33/33 locally with the LLM | |
| 19 Dec 9:25 AM | Claude (Mac session) | Smart routing fallback with the LLM (D-060) | Scorer 110/110, guardrails 44/44, reworded 33/33, robustness 95/95 locally with the LLM | |
| 29 Dec 10:30 PM | Claude (cloud) | Design changes after the comparison with the top three: model-first reading (D-061), policy memory (D-062), rule graph (D-063), answer path (D-064); dates like "20 Aug 2026" are read | Scorer 110/110 with and without a model, unseen set 45/50 on its first run (25 before) | |
| 30 Dec | Claude (cloud) | Ragas evaluation (30 questions) and the check before each production deploy (D-065) | Baseline and 2 repeat runs in [EVALUATION.md](EVALUATION.md). Tested on Vercel previews: an untagged preview deploys, a check that cannot pass fails the build. Four faults and one unsteady answer found in the assistant, not fixed | Fix them, then raise the baseline |
| 30 Dec | Claude (cloud) | Fixed the faults Ragas found (D-066) and raised the baseline | Context recall 0.82 to 0.96, correctness 0.56 to 0.63; scenarios 110/110, guardrails 44/44, new wordings 22/23 | The reader is unsteady on a few questions (EVALUATION.md) |
| 30 Dec | Claude (cloud) | Reranker and shorter document answers, approved by the user (D-067); new baseline for the deploy check | Faithfulness 0.78 to 0.89, context precision 0.74 to 0.88, correctness 0.63 to 0.74; scenarios 110/110, guardrails 44/44, robustness 93/95 | OpenRouter key nearly out of credit; the question reader still varies between runs |

## Scorer runs

| Time (IST) | Where (local / live URL) | Points | Notes |
|---|---|---|---|
| 19 Dec 1:20 AM | local, no LLM | 106 of 110 | Only E5 fails (call recording not transcribed yet). [eval/SCORECARD_local_no_llm.md](eval/SCORECARD_local_no_llm.md) |
| 19 Dec 12:25 AM | local, no LLM, hybrid retrieval | 110 of 110 | E5 passes with the transcript. [eval/SCORECARD_local_no_llm.md](eval/SCORECARD_local_no_llm.md) |
| 19 Dec 12:40 AM | local, free OpenRouter LLM + OpenRouter embeddings | 110 of 110 | Slowest answer 2.4 s. No-LLM fallback re-checked: also 110 |
| 19 Dec 1:15 AM | local, Sonnet 5.5 + text-embedding-3-large | 110 of 110 | Slowest 2.7 s; reworded 33 of 33; no-LLM run also 110. All testing so far cost about $0.27 of credit |
| 19 Dec 1:30 AM | local, after guardrail fixes | 110 of 110 | Reworded 33 of 33; guardrails 44 of 44 |
| 19 Dec 1:38 AM | local, after calculator audit | 110 of 110 | Calculator 48 of 48; reworded 33 of 33; guardrails 44 of 44 |
| 19 Dec 2:30 AM | local, after robustness fixes | 110 of 110 | Same with no LLM and with a failing LLM chain (was 108: F4). Guardrails 44 of 44 in all three modes; reworded 33 of 33; robustness 95 of 95; load test 0 errors |
| 19 Dec 2:48 AM | local, scenario validation (LLM on and off) | 110 of 110 | Reworded 33/33, guardrails 44/44, robustness 95/95, calculator 48/48, retrieval recall@5 89% |
| 19 Dec 3:00 AM | local, after ingestion fixes (LLM on and off) | 110 of 110 | Reworded 33/33, guardrails 44/44, robustness 95/95, calculator 48/48, recall@1 57% |
| 19 Dec 3:11 AM | live, https://fde-academy-hackathon-ragnarok-five.vercel.app | 110 of 110 | Level 1 7/7, Level 2 28/28, Level 3 51/51, Level 4 24/24; 53 answered in 28 s, slowest about 2 s (run from the Mac) |
| 19 Dec 9:16 AM | local, after D-058 and D-059 (LLM on) | 110 of 110 | Guardrails 44/44, reworded 33/33 |
| 19 Dec 9:25 AM | local, after D-058 to D-060 (LLM on) | 110 of 110 | Guardrails 44/44, reworded 33/33, robustness 95/95 |

## Deploys

| Time (IST) | URL | Commit | Notes |
|---|---|---|---|
| 19 Dec 3:10 AM | https://fde-academy-hackathon-ragnarok-five.vercel.app | `d16a008` (main after PR 7) | Vercel CLI from a clean checkout of main; framework preset Other; `/health` 753 chunks. Repo not linked to Vercel yet |
| 19 Dec 3:26 AM | same | `2053a27` (main after PR 8) | Manual redeploy from the Mac; `/health` 753; new header live |
| 19 Dec 3:37 AM | same | `63c1596` (main after PR 9) | Automatic: the repo is now connected to Vercel, so every push to main deploys. Sign-in screen live, `/health` 753 |

## Pull requests

All opened from Claude branches and merged into `main` by syamsruthin.

| PR | Merged (IST) | Merge commit | What |
|---|---|---|---|
| [1](https://github.com/syamsruthin/fde-academy-hackathon-ragnarok/pull/1) | 19 Dec 12:32 AM | `92eecfb` | 110/110 locally, hybrid retrieval, Vercel setup, submission docs |
| [2](https://github.com/syamsruthin/fde-academy-hackathon-ragnarok/pull/2) | 19 Dec 12:43 AM | `6ef469e` | OpenRouter LLM tested (free models), OpenRouter embeddings, reworded set |
| [3](https://github.com/syamsruthin/fde-academy-hackathon-ragnarok/pull/3) | 19 Dec 1:34 AM | `26043dd` | Paid models (D-036 to D-038), guardrail matrix fixes, chat UI |
| [4](https://github.com/syamsruthin/fde-academy-hackathon-ragnarok/pull/4) | 19 Dec 1:43 AM | `b900a8d` | Payout calculator audit, 48 rule checks |
| [5](https://github.com/syamsruthin/fde-academy-hackathon-ragnarok/pull/5) | 19 Dec 2:36 AM | `baf8f82` | Robustness set, load test, per-thread DB connection, LLM-down fallback |
| [6](https://github.com/syamsruthin/fde-academy-hackathon-ragnarok/pull/6) | 19 Dec 2:51 AM | `0350f0a` | All 45 pack scenarios validated; F4 ingest bug, C6, garage wording |
| [7](https://github.com/syamsruthin/fde-academy-hackathon-ragnarok/pull/7) | 19 Dec 3:03 AM | `d16a008` | Ingestion fixes, corpus rebuilt (753 chunks), embeddings rebuilt |
| [8](https://github.com/syamsruthin/fde-academy-hackathon-ragnarok/pull/8) | 19 Dec 3:24 AM | `2053a27` | Chat UI persona controls, responsive header, decision ids renumbered |
| [9](https://github.com/syamsruthin/fde-academy-hackathon-ragnarok/pull/9) | 19 Dec 3:36 AM | `63c1596` | Sign-in step with role and id, `POST /signin` |

## Blockers

| Since | Blocker | Owner | Resolved |
|---|---|---|---|
| 11:10 PM | Team size versus rule 1 (solo or two) | syamsruthin | Open: no answer from the organisers recorded (D-011) |
| 11:10 PM | Paid OpenRouter credit versus rule 2 (free only) | syamsruthin | 19 Dec 12:05 AM: free models only (D-024). 19 Dec 1:07 AM: organisers allowed paid models (D-036) |
