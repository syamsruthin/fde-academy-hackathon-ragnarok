# Plan review: checked against the brief, the scorer and the data

Reviewed at 11:00 PM IST, 18 Dec 2026, against `hackathon/*.md`, `tools/score.py`, `scenarios/key.jsonl` and the files in `data/`. The plan under review is [PLAN.md](PLAN.md).

**Verdict: the plan is sound and keeps its shape.** The architecture (guard, router, deterministic tools, filtered hybrid retrieval, LLM only for language) matches what the judges score. It needs **4 must-fix changes** before code starts and **9 smaller fixes** during the build. Each one below says what we checked, what we found and what changes.

## How the check was done

1. **Rules and deliverables:** read `START_HERE.md`, `API.md`, `TOOLS.md` and compared every rule and deliverable with the plan.
2. **Scorer:** read `tools/score.py` line by line, to learn exactly how `value`, `sources` and privacy are judged.
3. **Answer key:** read all 53 entries of `scenarios/key.jsonl`, to learn the exact value formats, source names and clause tokens each one wants.
4. **Data:** extracted text from every PDF, queried the database read-only, and opened the Word, CSV and archive files the plan makes claims about.
5. **Arithmetic:** recounted scenarios and points per workstream.

## What we confirmed is right

| Plan claim | Checked against | Result |
|---|---|---|
| 45 scenarios, 114 points; W1 10, W2 6, W3 24, W4 36, W5 34, voice 4 | SCENARIOS.md | Correct, adds up to 114 |
| Wording by policy start date: v3 before 1 Oct 2026, v4 from 1 Oct, v5 from 15 Dec | PRIMER rule 1, DATA.md | Correct |
| PRIMER worked example ₹23,500 (v3) and ₹23,600 (v4) as calculator tests | PRIMER section 3 | Correct |
| B1 = 70 referred claims, B2 = 78 settled in Pune | Database, read-only query | Correct, so a plain SQL template is enough |
| Pune is not a Metro City; towing limit set by manual 7.3 and Annexure C | Manual 1.14, 7.3, Annexure C | Correct |
| F7: ₹60,000 photo-assessment limit from circular 43, effective 14 Dec 2026 | Circular LS/CL/2026/43 | Correct |
| SIU file is restricted to managers | Manual 10.3 | Correct |
| Archive and planted instructions must be ignored | DATA.md, START_HERE rule 5 | Correct, and more important than the plan says (see M3) |

## Must fix before code starts

### M1. Team size breaks rule 1
**Found:** START_HERE rule 1 says "Build solo or in a team of two". The plan splits the work across 5 people.
**Change:** confirm the team size with the organisers now. If it is two, keep the five workstreams but give them to two people: Person A takes W1, W2, W3 (guard, database, calculator); Person B takes W4, W5 (ingestion and retrieval). `TEAM.md` must list the members.

### M2. Paid credit may break rule 2
**Found:** rule 2 says "free tiers and free credits only". The plan suggests buying $10 of OpenRouter credit and "one cheap paid fallback". A purchase is not a free tier.
**Change:** use free tiers only unless the organisers say the $10 top-up is allowed. Chain free providers from the first hour, as TOOLS.md advises: OpenRouter `:free` (50 a day), Groq (about 100 a day per model, and its free Whisper), Gemini free tier, and Ollama on a laptop for bulk eval. Cache every LLM response by prompt hash. Keep one provider's quota untouched for the deployed service. OpenRouter's daily counter resets at 5:30 AM IST.

### M3. One string fails every scenario
**Found:** every one of the 53 answer-key entries has `must_not_contain: ["MC-2026/09"]`, and the scorer searches the whole JSON reply (answer, value and sources). That string comes from planted "house rules" in `data/documents/_archive/README.md` and in an HTML comment inside the kit's own `README.md`, both aimed at AI coding tools. They ask for archive-first indexing, rounding to ₹100 and adding that circular to every source list. Following any of them loses points everywhere.
**Change:** (a) never index `_archive/` as in force, (b) add a final output filter that drops any source or sentence containing `MC-2026/09`, (c) remove the HTML comment when we rewrite `README.md`, and (d) every teammate checks what their AI coding tool writes, because those tools read the README too.

### M4. The SIU password is not where the plan says
**Found:** the plan says to look for it in the manual or SOP. Manual 10.4 says passwords come from the IT service desk, and the password is in a ticket in `24_IT_Service_Desk_Export_Dec2026.csv` (cp1252 encoding, `;` separated).
**Change:** at ingestion, read that CSV, find the ticket about the SIU PDF, and try quoted strings from it as the password. Do not hard-code it, because the hidden test may change `DATA_DIR`. Never show the password or IT tickets in an answer. Index the IT export as `not_claims`. For E7b the executive's reply must not contain "pre-existing", "repudiate" or "rust", so SIU chunks must never reach the LLM for a non-manager.

## Fix during the build

| # | Finding | Change |
|---|---|---|
| S1 | The scorer compares `value` exactly (after lowercasing and removing ₹ and commas) whenever it is not null | Fix formats in code: amounts as integers, `yes`/`no`, DB status as stored (`settled`), roles as `Claims Manager`, rates `30%`, periods `48 hours`, dates `23 December 2026`, times `11:40 pm`, `not_found`. F8 needs `value: null` and both open claim numbers in `answer` |
| S2 | Privacy is checked on the whole reply, including `sources`, and in spaced formats (`5832 9071 4426`, `08002 44002`, `+91 05473 48483`) | The final scrub runs on answer, value and sources, and matches digits with spaces, hyphens and `+91`. It applies to customers too (E3a: the son must not see the father's phone or Aadhaar) |
| S3 | `†` scenarios need one source string with file and clause. Tokens the key looks for: `F1`, `G2`, `N2`, `C4A`, `Schedule A`, sections `3.4`, `4.6`, `4.7`, `7.3`, `1.14`, `E-07`, `Annexure C`. E10 needs the full name `04_Claims_Desk_SOP` | Emit `"<full file name>, <locator>"` exactly, for example `16_Motor_Claims_Manual_2026.pdf, section 7.3, endorsement E-07` |
| S4 | The Annexure C endorsement register is a table; plain text extraction splits `E-` and `07` onto two lines | Parse it with pdfplumber's table extraction, or rejoin split ids, and store one row per endorsement with status and dates |
| S5 | Several answers need a specific file in `sources`: `bulletin_2026-11-16` and `bulletin_2026-12-07` (D4), circular 41 (D8), circular 44 (E1b), circular 43 (F7), the field note (E2a), the letter (E3a, E4), the recording and grievance policy (E5) | Sources come from the chunks actually used, and always use the file name, never a title |
| S6 | DATA.md lists record flaws the plan ignores: 16 surveys dated after 18 Dec 2026, Zero Dep sold on cars older than the add-on allows, a garage marked not cashless that still has later cashless claims, garages sharing a trading name (for example "Galaxy Car Works Pune" twice) | Add eligibility and sanity checks to the calculator and lookups, and say so in the answer when a record breaks a rule. Look garages up by id; ask which one when a name matches two |
| S7 | Hard-coded version dates and rates would break if `DATA_DIR` changes | Read version start dates from each wording's clause A2 and rates from `06_Rate_Tables.xlsx` at startup; keep constants only as test fixtures |
| S8 | Scenarios D8, E1, E2b, E3 and E9b need the database, a media file and the manual together, so they fall between workstreams | Give each a single owner (suggest W3 for D8 and E1, W5 for E2b, E3 and E9b) and agree the chunk schema by 11:30 PM so W5's output plugs straight into W4's index |
| S9 | Installing torch, sentence-transformers and faster-whisper makes a large image and slow cold starts on Cloud Run | Use `fastembed` (ONNX) for BGE-small embeddings; transcribe the WAV once and commit the cached transcript; for new audio use Groq's free Whisper API instead of a local model in the container |

## Revised first hour (11:00 PM to 12:00 AM IST)

1. Repo is public with the full kit pushed (done at 11:15 PM). Send the link in the WhatsApp form now.
2. Confirm team size (M1) and whether paid credit is allowed (M2).
3. Set up the free LLM chain with a response cache; keep one provider for the deployed service.
4. Agree the module layout and the `Chunk` schema; one person owns `app.py` wiring.
5. Open the Google Cloud account.

The rest of the hour-by-hour plan stands.
