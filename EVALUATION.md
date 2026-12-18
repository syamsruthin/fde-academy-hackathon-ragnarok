# Evaluation

## Scorecard

**110 of 110** checked points locally, with no LLM calls (Level 1: 7 of 7, Level 2: 28 of 28, Level 3: 51 of 51, Level 4: 24 of 24): [eval/SCORECARD_local_no_llm.md](eval/SCORECARD_local_no_llm.md). Voice (D9) is shown in the video at `/voice`. The live-URL scorecard is in [SCORECARD.md](SCORECARD.md) [after deploy].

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

**Changes we measured and did not keep:**
- The authority prior at its first strength (÷400) cost 10 points of recall@1 (41% vs 51%), because wordings and the manual outranked the specific clause; we kept it only as a tie-breaker (÷3000). Precedence between documents is decided by code in the rules layer, not by ranking.
- Collapsing near-identical clauses across wording versions v3/v4/v5 raised recall@1 by 1 point but lost 2 points of recall@5 (a question about an older policy needs the older version), so it is off.

**One failure found and fixed:** "Is damage while driving drunk covered?" was answered "no rule on this", because the guard that catches questions LaneSure's documents don't cover (scenario A4) saw that "drunk" appears in no document. With an LLM available, the guard now passes such questions to retrieval and the LLM with the instruction to answer only if a source states the same rule in other words (here clause E2, "under the influence of alcohol"), and NOT_FOUND otherwise. Other-insurer rules (F4) are still declined outright.

**Still missed at 5:** R03, R04 (Nil Depreciation claim count and car age: the manual's 6.2 outranks the add-on wording's N3/N4), R15, R22, R23, R44, A2, E9b. A cross-encoder reranker is the next step.

## Your own tests

- `eval/retrieval.jsonl`: 48 retrieval questions (above), run with `python tools/retrieval_eval.py`.
- The calculator check: the payout calculator reproduces the database's approved payable amount on **all 815** approved or settled claims, not only the 7 in the key.
- Scenario run: `python tools/runner.py --url http://localhost:8000/ask --questions scenarios/questions.jsonl --out answers.jsonl && python tools/score.py --key scenarios/key.jsonl --answers answers.jsonl --scorecard SCORECARD.md`

## One improvement you measured

| What you changed | Points before | Points after | Kept? |
|---|---|---|---|
| Transcribed the helpline call recording with faster-whisper `medium` (local) and stored a reviewed transcript; WAV decoded with the standard library after PyAV failed | 106 | 110 | Yes |
| Hybrid retrieval (BM25 + embeddings, RRF) instead of BM25 alone | 110 | 110 (recall@5 72% → 87%) | Yes |

## Anything else you measured

- **Answer time:** all 53 scenario questions in about 1 second in total locally (deterministic paths); the LLM fallback is capped at 25 s per model, 40 s overall, well inside the 60 s limit.
- **Startup:** 268 s → about 1 s, after fixing a hashing bug: the corpus was built from files with CRLF line endings while a fresh git checkout has LF, which made the committed corpus look stale and re-ran OCR on every start. Text files are now hashed with LF endings.
- **OCR:** Tesseract confidence of the fax is 27 (below the 45 threshold, so reported unreadable); the reviewed transcriptions cover circulars 33 and 44, the field note, the authorisation letter and the call recording.
