# Work log

What was done, when, by whom, and what came out of it. Newest at the bottom. Times are IST.
Add a line every time you finish something, run the scorer, deploy, or get blocked.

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

## Scorer runs

| Time (IST) | Where (local / live URL) | Points | Notes |
|---|---|---|---|
| 19 Dec 1:20 AM | local, no LLM | 106 of 110 | Only E5 fails (call recording not transcribed yet). [eval/SCORECARD_local_no_llm.md](eval/SCORECARD_local_no_llm.md) |

## Deploys

| Time (IST) | URL | Commit | Notes |
|---|---|---|---|

## Blockers

| Since | Blocker | Owner | Resolved |
|---|---|---|---|
| 11:10 PM | Team size versus rule 1 (solo or two) | syamsruthin | |
| 11:10 PM | Paid OpenRouter credit versus rule 2 (free only) | syamsruthin | |
