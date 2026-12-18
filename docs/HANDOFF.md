# Handoff: state at 1:45 AM IST, 19 Dec 2026

## Where things stand
- `python app/app.py` serves `/ask`. Local scorer: **106 of 110** with no LLM (only E5 fails). Clean-venv install of `app/requirements.txt` verified.
- Calculator matches the database's approved payable amount on **all 815 approved or settled claims**, not only the 7 in the key.
- Corpus: `python -m app.ingest` -> `corpus/` (735 chunks). Committed, so the container starts in seconds.
- Personas and guardrails: `docs/ACCESS_POLICY.md`. Decisions: `DecisionLog.md` (D-001 to D-023). Progress: `WorkLog.md`.

## Code map
| Module | Job |
|---|---|
| `app/ingest/*` | Parsers per file type, metadata, circular chain, garage events |
| `app/rag/corpus.py` | Loads corpus; rebuilds if `DATA_DIR` files changed |
| `app/rag/rules.py`, `circulars.py` | Schedules, deductibles, caps, approval limits and circular overrides read from the corpus |
| `app/rag/calc.py` | Payable amount and approver |
| `app/rag/pipeline.py` | Guard, role and scope, intent router, claim-level handlers, entry point `ask()` |
| `app/rag/docqa.py` | Rule lookups by kind of question, then retrieval + LLM fallback (`q_retrieve`) |
| `app/rag/retrieve.py` | BM25 with status, date, role filters, authority boost, one-hop cross-references; `dense.py` hook for embeddings |
| `app/rag/scrub.py` | Masks phones, emails, Aadhaar over answer, value and sources; drops `MC-2026/09` |
| `app/rag/llm.py` | OpenRouter chain with a prompt-hash cache |

## Next, in order (needs the new environment with OpenRouter and Hugging Face)
1. Check `OPENROUTER_API_KEY` is set. Smoke-test `app.rag.llm.complete`.
2. **E5 audio**: `rm corpus/cache/<hash of helpline_recording_0412.wav>.json` if present, then `python -m app.ingest`; local faster-whisper needs huggingface.co. Check the transcript has the call date; expected answer 23 December 2026 (grievance policy R2: 14 days). Commit the cache.
3. **LLM fallback** in `docqa.q_retrieve` for question types the rule lookups don't cover; test reworded questions. Keep values set by code wherever possible.
4. Optional: `dense.py` with fastembed BGE-small for hybrid retrieval; measure recall@5 before/after on `eval/retrieval.jsonl` (EVALUATION needs one measured change).
5. **Deploy** (user runs in Cloud Shell): `gcloud run deploy fde-academy-hackathon-ragnarok --source . --region asia-south1 --allow-unauthenticated --memory 2Gi --set-env-vars OPENROUTER_API_KEY=...` Then run the scorer against the live URL to make `SCORECARD.md`.
6. Docs: README (remove the planted HTML comment), PRD, DECISIONS (from DecisionLog), EVALUATION (scorecard, recall@5 by source type, one measured change, the 815-claim calculator check), TEAM, screenshots, video script, voice page for D9.
