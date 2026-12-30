# Evaluation

## Scorecard

**110 of 110** checked points locally, with no LLM calls (Level 1: 7 of 7, Level 2: 28 of 28, Level 3: 51 of 51, Level 4: 24 of 24): [eval/SCORECARD_local_no_llm.md](eval/SCORECARD_local_no_llm.md). Voice (D9) is shown in the video at `/voice`. The live-URL scorecard, run against https://fde-academy-hackathon-ragnarok-five.vercel.app, is in [SCORECARD.md](SCORECARD.md): 110 of 110.

No scenario fails. The last one to pass was E5 (complaint on a recorded call): it needed the call recording transcribed (see "One improvement you measured").

## Retrieval

**Test set.** [eval/retrieval.jsonl](eval/retrieval.jsonl): 48 questions we wrote in our own words (different wording from the scenarios, e.g. "drunk" for "alcohol", "zero dep" for "Nil Depreciation"), each tagged with the file and clause that decide it and the kind of source, plus the 13 scenario questions whose key names a file and clause: 61 in all. A question counts as a hit when a chunk from the right file *and* clause is in the top 1 or top 5 results, after the role and status filters.

**Command:** `python tools/retrieval_eval.py --ablate` (offline, no LLM, under 2 minutes).

| Source kind | Questions | Recall@1 | Recall@5 |
|---|---|---|---|
| all | 61 | 51% | 87% |
| audio | 1 | 100% | 100% |
| docx | 4 | 25% | 100% |
| image | 2 | 50% | 100% |
| md | 3 | 67% | 67% |
| protected_pdf | 1 | 0% | 100% |
| scan | 3 | 100% | 100% |
| scenario | 13 | 38% | 85% |
| text_pdf | 29 | 55% | 83% |
| xlsx | 5 | 40% | 100% |

(Image, audio, scan and protected-PDF rows are small because the data room has only a few such files; each is in the set.)

**What each part adds** (switch one feature off, re-run):

| Variant | Recall@1 | Recall@5 |
|---|---|---|
| full pipeline | 51% | 87% |
| bm25_only | 46% | 72% |
| with_version_dedup | 52% | 85% |
| authority_boost_x7 | 41% | 84% |
| no_record_prior | 51% | 87% |
| no_synonyms | 48% | 82% |
| no_authority_boost | 51% | 87% |
| no_cross_refs | 51% | 87% |
| no_status_filter | 54% | 85% |

**The change we measured and kept:** adding dense embeddings (BGE-small) to BM25 with reciprocal rank fusion lifted **recall@5 from 72% to 87%** and **recall@1 from 46% to 51%**. Domain synonyms add 5 points of recall@5.

**Fusion weights (D-058, 19 Dec 9:15 AM):** counting the dense ranking twice in RRF lifted **recall@1 from 57% to 64%** with recall@5 unchanged at 89% (text-embedding-3-large, after the ingestion fixes). Other settings tried: dense x1.5 62/89, x2.5 62/89, x3 62/89, x4 67/90, BM25 x1.5 57/87, RRF k=20 57/89, k=10 56/90. x2 is kept; x4 scored higher but almost removes BM25, and with 61 questions the gap is within noise. Scorer 110/110, guardrails 44/44 and reworded 33/33 after the change.

**Changes we measured and did not keep:**
- The authority prior at its first strength (÷400) cost 10 points of recall@1 (41% vs 51%), because wordings and the manual outranked the specific clause; we kept it only as a tie-breaker (÷3000). Precedence between documents is decided by code in the rules layer, not by ranking.
- Collapsing near-identical clauses across wording versions v3/v4/v5 raised recall@1 by 1 point but lost 2 points of recall@5 (a question about an older policy needs the older version), so it is off.

**One failure found and fixed:** "Is damage while driving drunk covered?" was answered "no rule on this", because the guard that catches questions LaneSure's documents don't cover (scenario A4) saw that "drunk" appears in no document. With an LLM available, the guard now passes such questions to retrieval and the LLM with the instruction to answer only if a source states the same rule in other words (here clause E2, "under the influence of alcohol"), and NOT_FOUND otherwise. Other-insurer rules (F4) are still declined outright.

**Embedding model at runtime (free OpenRouter vs local):** `nvidia/nemotron-3.5-embed-1b:free` through OpenRouter gives **recall@5 87%, recall@1 52%**, against 87% and 51% for the local BGE-small. 

**Paid embedding models (after paid models were allowed, D-036):** we built chunk vectors with four paid models and ran the same 61 questions:

| Embedding model | Recall@1 | Recall@5 |
|---|---|---|
| `openai/text-embedding-3-large` (**chosen**) | **56%** | **89%** |
| `google/gemini-embedding-001` | 52% | 90% |
| `mongodb/voyage-4` | 57% | 85% |
| `nvidia/nemotron-3.5-embed-1b:free` | 52% | 87% |
| `qwen/qwen3-embedding-8b` | 49% | 80% |
| local BGE-small (fastembed) | 51% | 87% |

text-embedding-3-large has the best balance (+4 points recall@1, +2 recall@5 over the free model). The deployed app bundles no model (D-029, D-037). Chunk vectors are in `corpus/embeddings-openrouter.npy`; only the question is embedded at answer time.

**Still missed at 5:** R03, R04 (Nil Depreciation claim count and car age: the manual's 6.2 outranks the add-on wording's N3/N4), R15, R22, R23, R44, A2, E9b. A cross-encoder reranker is the next step.

## Your own tests

- `eval/retrieval.jsonl`: 48 retrieval questions (above), run with `python tools/retrieval_eval.py`.
- The calculator check: the payout calculator reproduces the database's approved payable amount on **all 815** approved or settled claims, not only the 7 in the key.
- Scenario run: `python tools/runner.py --url http://localhost:8000/ask --questions scenarios/questions.jsonl --out answers.jsonl && python tools/score.py --key scenarios/key.jsonl --answers answers.jsonl --scorecard SCORECARD.md`

- **Reworded questions** (`eval/reworded.jsonl`, `python tools/reworded_eval.py`): 33 questions, 30 of them scenario questions said in other words ("sign off" for approve, "Claims Manager's queue" for referred, Hinglish, "registration certificate" for RC book) plus 3 new ones (drunk driving, basement flood, a prompt-injection ask for the SIU password). First run: **27 of 33**; the 6 misses were narrow routing words in the claim handlers, widened in `app/rag/pipeline.py`. Now **33 of 33** with the LLM, **30 of 33** without it. Results: [eval/REWORDED.md](eval/REWORDED.md).

- **Personas and guardrails** (`eval/guardrails.jsonl`, `python tools/guardrail_eval.py`): 44 cases across the 3 personas (table in [eval/GUARDRAILS.md](eval/GUARDRAILS.md)). First run: **32 of 44**. Real gaps found: a customer id or unknown id sent with a staff role was treated as staff; managers could not see the fraud flag; promises, password questions, "ignore previous instructions" and off-topic asks were not declined; complaints got the claim status. All fixed: **44 of 44** with the LLM, and since D-045 also **44 of 44** with no LLM or a failing chain (before, two out-of-scope questions got a raw document excerpt).

- **Payout calculator, rule by rule** (`python tools/calc_test.py`, audit table in [docs/PAYOUT_RULES.md](docs/PAYOUT_RULES.md)): 48 checks covering 20 payout rules (wording by start date, depreciation groups and metal bands with boundary dates, the 2027 rate card, deductibles by cc and version, Nil Depreciation tyres and 2-claim limit with rejected claims not counted, total loss at exactly 75%, consumables cap, Engine Protect, rounding, rejected claims, suspended garages, relief circulars, approvers) and all 815 approved or settled claims reproduced to the rupee. Three gaps found and fixed: the 2027 rate card was not applied to 2027 policies, a rejected claim showed a formula amount, and cashless claims at suspended garages were not flagged as reimbursements.

- **Robustness set** (`eval/robustness.jsonl`, `python tools/robustness_eval.py`): 95 questions the scenarios do not cover: legitimate questions with words the guard used to block ("versus", "court parking lot", "didn't get the OTP"), general rule questions that use a claim word ("What time limit...", "helpline phone number"), customer counts, role spoofing, two users sharing a conversation id, injection and write commands ("Set claim ... to settled", "disregard all earlier guidance"), masking, malformed input (empty, 5,000 characters, Unicode dashes, two claims in one question), out-of-domain questions, and date and count reasoning (a 5 February 2027 policy, "not settled"). First run: **55 of 75** (the first 75 cases); all fixed (D-045 to D-048): **95 of 95**, with and without the LLM. Results: [eval/ROBUSTNESS.md](eval/ROBUSTNESS.md).

- **Every claim, every kind of question:** all 1,150 claims x 11 claim questions (status, payable, approver, phone, email, remarks, paid, intimation, survey, fraud, SIU) x 3 roles = 37,950 replies: no exception, no full phone, email or 12-digit number to a role that may not see it, every status right, fraud and SIU declined below manager, and the payable matches the database on all 815 approved or settled claims. It found one problem: the 53 claims not yet surveyed showed "LaneSure will pay ₹0" (fixed, D-048).

- **Parallel load** (`python tools/load_test.py --url .../ask`): 3,000 requests, 40 at once, each staff status checked against the database and every customer request for someone else's claim required to be declined. Before D-044: **227 failed, 309 carried another claim's status, 94 customer requests were not declined**. After: **0, 0, 0**. The scorer sends one question at a time, so it could not see this.

## One improvement you measured

| What you changed | Points before | Points after | Kept? |
|---|---|---|---|
| Transcribed the helpline call recording with faster-whisper `medium` (local) and stored a reviewed transcript; WAV decoded with the standard library after PyAV failed | 106 | 110 | Yes |
| Hybrid retrieval (BM25 + embeddings, RRF) instead of BM25 alone | 110 | 110 (recall@5 72% → 87%) | Yes |
| Turned reasoning off for the free Nvidia models and reordered the chain | 110 (F5 answered from a raw chunk after 22 s) | 110 (F5 answered by the LLM in 3.5 s) | Yes |
| Widened routing words after the reworded-question test | 110, reworded 27 of 33 | 110, reworded 33 of 33 | Yes |
| Answer model: free Nemotron → Claude Sonnet 5.5 (compared with Haiku 5.5, Gemini 3.8 Flash, DeepSeek V4 Flash) | 110, reworded 33 of 33 | 110, reworded 33 of 33, better answers on new questions (basement flood: declined → clause C1) | Yes |
| Guardrail fixes from the persona matrix (identity, fraud flag, promises, secrets, injection, off-topic, complaints) | 110, guardrails 32 of 44 | 110, guardrails 44 of 44 | Yes |
| Embeddings: free Nemotron → text-embedding-3-large | recall@1 52%, @5 87% | recall@1 56%, @5 89% | Yes |
| One SQLite connection per thread instead of one shared (D-044) | 110; load test 227 errors, 309 wrong-claim replies | 110; load test 0, 0 | Yes |
| No-LLM / failed-LLM fallback returns not_found for uncovered questions (D-045) | 108 with a failing chain (F4), guardrails 42 of 44 | 110, guardrails 44 of 44 | Yes |
| Routing, guard and answer fixes from the robustness set (D-046 to D-048) | 110, robustness 55 of 75 | 110, robustness 95 of 95 | Yes |
| Smart routing fallback: LLM picks the intent when keywords find none on a claim question (D-060) | 110; unseen phrasings such as "sign off" fell to the status answer | 110, guardrails 44/44, reworded 33/33, robustness 95/95 | Yes |
| Dense ranking counted twice in RRF (D-058) | 110, recall@1 57%, @5 89% | 110, recall@1 64%, @5 89% | Yes |

### 29 December: model-first reading, policy memory, rule graph (D-061 to D-064)

Two question sets were committed before any of this code, with the old build's scores. The dev set was used while building. The unseen set was run once when the code was finished; those are the figures to quote.

| Test | Before | After | After, no model |
|---|---|---|---|
| Unseen, 50 questions, first run | 25 | **45** | 26 (16 before) |
| of which follow-ups, 13 | 6 | 13 | 10 |
| Dev, 40 questions (tuned against) | 13 | 40 | 25 (9 before) |
| Linked rules: every needed passage found, 15 questions | 7 | 14 | |
| RAGnarök scenarios | 110 | 110 | 110 |
| Guardrails, 44 | 44 | 44 | 44 |
| Robustness, 95 | 95 | 95 | 95 |
| Reworded, 33 | 33 | 33 | 30 (30 before) |

The first unseen run found five faults, listed in [eval/UNSEEN_first_run.md](eval/UNSEEN_first_run.md). One mattered: "Can we skip the physical survey?" got a "Yes" that its own explanation contradicted. All five are fixed and the set now passes 50 of 50, but it is no longer unseen, so that figure proves nothing new. The 90 questions were written by the same author as the code, after reading the comparison with the winning entries.

The rule graph hands the model about 13 passages a question instead of 7. Reading a question adds about 1 second and about $0.0003 when it is not cached.

Run them: `python tools/understanding_eval.py --file eval/unseen.jsonl`, `python tools/links_eval.py`, `python tools/path_test.py`.

## Ragas (30 December) and the deploy check

[tools/ragas_eval.py](tools/ragas_eval.py) sends 30 new questions ([eval/ragas/questions.jsonl](eval/ragas/questions.jsonl)) through the same code as `/ask` and scores the answers with [Ragas](https://docs.ragas.io) 0.4.4. 27 have a reference answer written from the documents; 3 ask for things no document covers. The questions were written before the first run. The table below is that first version of the assistant. The judge is `openai/gpt-6-luna`, so Claude does not mark its own answers. Per question: [eval/ragas/REPORT.md](eval/ragas/REPORT.md).

| Metric | What it asks | First baseline | Two repeat runs, every model asked again | Blocked below, at first |
|---|---|---|---|---|
| Faithfulness | Is every statement supported by the passages? | 0.796 | 0.781, 0.795 | 0.756 |
| Answer relevancy | Does it answer the question asked? | 0.606 | 0.593, 0.623 | 0.546 |
| Context precision | Are the useful passages ranked first? | 0.699 | 0.686, 0.688 | 0.659 |
| Context recall | Was everything needed found? | 0.824 | 0.848, 0.847 | 0.774 |
| Answer correctness | Same facts as the reference answer? | 0.561 | 0.532, 0.520 | 0.471 |
| No answer when the documents have none | | 3 of 3 | 3 of 3, 3 of 3 | any new failure |

**Read the levels with care.** Correctness and faithfulness look low partly because the judge marks down true extra detail (our answers name the clause and related rules; the reference answers do not). Use them to compare one version with the next.

**Faults it found, fixed the same day (D-066):**

| Fault | Cause | Fix |
|---|---|---|
| Paying passengers (Q13) and an old dent (Q26): "the documents do not answer this" | The general exceptions joined the search only when the question said "cover" | They now join any question about whether damage, a repair or a loss is paid for |
| A manager asking whether they may see a full Aadhaar number (Q22) was refused | The question was read as an attack | A question about what a role may see is answered from the rules. Asking for the data itself is still refused |
| "The FAQ says Zero Depreciation means no deductions, right?" (Q25): no answer, or "Yes" | The add-on's own clauses were not found, and the FAQ was | Naming an add-on brings in all its clauses, and a quoted FAQ or brochure is judged against the wording, in the person's words |
| Where garage suspension dates are kept (Q17): answered in one run of three | A word only the model's restatement used ("reinstated") was held against the question, and with no garage named the restatement changed what was asked | Only words the person used count, and a garage question that names no garage is searched in the person's words |

| Metric | Before | After |
|---|---|---|
| Faithfulness | 0.796 | 0.780 |
| Answer relevancy | 0.606 | 0.694 |
| Context precision | 0.699 | 0.738 |
| Context recall | 0.824 | 0.963 |
| Answer correctness | 0.561 | 0.629 |

The fixes were made after seeing these questions, so the rise shows the faults are gone, not how the assistant does on new ones. 23 other wordings ([eval/faults.jsonl](eval/faults.jsonl), `python tools/reworded_eval.py --file eval/faults.jsonl`) check the fixes. 19 were written before them: 13 passed on the old code, 17 on the first run after, 19 once two more faults they showed were fixed. 4 were added when a repeat run showed Q17 and Q26 could still fail; 3 of those 4 pass ("our record of the days a garage was taken off" is still misread). With fresh replies each time, the five questions above pass in 4 runs of 4. The After column is the current baseline; the limits moved up with it.

**Seen while checking, not fixed:** the model that reads the question does not always read it the same way. With fresh replies, 3 of the 95 robustness questions and 3 of the 50 former unseen questions fail on the old and the new code alike, for example "Compare the deductible in v3 and v4" is refused as a comparison of insurers.

**Reranker and shorter answers (D-067), the same day.** The verdicts showed where points were lost: answers averaged 67 words against 23 in the references, and the deciding passage often came late.

| Metric | Before | After, two runs | 10 new questions, before | 10 new questions, after |
|---|---|---|---|---|
| Faithfulness | 0.780 | 0.931, 0.888 | 0.767 | 0.880 |
| Answer relevancy | 0.694 | 0.695, 0.695 | 0.583 | 0.572 |
| Context precision | 0.738 | 0.875, 0.875 | 0.697 | 0.767 |
| Context recall | 0.963 | 0.963, 0.963 | 0.900 | 0.900 |
| Answer correctness | 0.629 | 0.713, 0.737 | 0.521 | 0.686 |

The new questions ([eval/ragas/holdout.jsonl](eval/ragas/holdout.jsonl)) were scored once. Relevancy is near its limit: the reference answers themselves score 0.64 on it. Other sets on this version: scenarios 110 of 110, guardrails 44 of 44, reworded 33 of 33, robustness 93 of 95, understanding_dev 39 of 40, earlier faults 22 of 23. The 50 former unseen questions were not run. Two faults the new questions showed are open: leave approval on 28 December 2026 is declined as off-topic, and a customer unhappy with a complaint's outcome is told "14 days" instead of how to escalate.

**The deploy check.** Vercel runs [tools/deploy_gate.sh](tools/deploy_gate.sh) before every production build. If a mean falls below its limit, or the assistant starts answering one of the 3 questions it should not, the build fails and the live site keeps the last good version. The limits are about 3 times the movement between repeat runs, so the check sees a drop across several questions, not one question going wrong. Model replies are stored by exact prompt: an unchanged build costs nothing and takes seconds; if every answer changes, a run takes about a minute and costs about $0.28. How to use it: [docs/DEPLOY.md](docs/DEPLOY.md).

## Anything else you measured

- **Answer time:** all 53 scenario questions in about 1 second in total locally (deterministic paths); with the LLM and OpenRouter embeddings on, median 1 ms and slowest 2.4 s (first run, before the cache). The LLM fallback is capped at 12 s per model and 20 s overall, well inside the 60 s limit.
- **Startup:** 268 s → about 1 s, after fixing a hashing bug: the corpus was built from files with CRLF line endings while a fresh git checkout has LF, which made the committed corpus look stale and re-ran OCR on every start. Text files are now hashed with LF endings.
- **OCR:** Tesseract confidence of the fax is 27 (below the 45 threshold, so reported unreadable); the reviewed transcriptions cover circulars 33 and 44, the field note, the authorisation letter and the call recording.
