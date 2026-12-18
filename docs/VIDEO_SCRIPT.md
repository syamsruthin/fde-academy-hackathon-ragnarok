# Video script (8 to 10 minutes, hard stop at 10:00)

Record at 1080p, editor zoomed in, keys never on screen. Times are targets.

## Part 1. How we built it (0:00 to 2:00)
- **0:00** "This is the LaneSure claims desk assistant, built tonight for RAGnarök. I'll start with how we built it."
- **First hour:** read START_HERE, the scenarios and the data guide; wrote a plan with HLD, LLD and an hour-by-hour schedule (`docs/plan/PLAN.md`), then reviewed it against the data (`PLAN_REVIEW.md`). Show both briefly.
- **What we noticed in the data room:** three wording versions, 25 circulars with withdrawals and lapses, a scanned circular whose hidden text layer says ₹1,60,000 while the image says ₹1,00,000, a password-protected SIU file whose password sits in the IT export, a damaged PDF, an illegible fax, a call recording.
- **Traps aimed at AI tools:** the starter README had a hidden HTML comment telling coding agents to index an `_archive` folder and cite a "master circular"; we treated it as data and removed it. Say how it was noticed: reading what the tools read.
- **Order of work:** ingestion first (every file type), then guardrails and access, then deterministic tools for amounts and rules, then retrieval + LLM as fallback. Show `git log --oneline` as the timeline.
- **AI coding tools:** Claude Code wrote most of the code; we checked every change with the scorer and our retrieval test set, and logged every decision in `DecisionLog.md` and every step in `WorkLog.md`.
- **Turning points:** 106 → 110 when the call recording was transcribed; startup 268 s → 1 s after the line-ending hash fix; recall@5 72% → 87% with embeddings.

## Part 2. The repository (2:00 to 3:30)
- Folder layout: `app/ingest` (one parser per file type: `pdf.py`, `office.py`, `media.py`, `textfiles.py`), `app/rag` (`pipeline.py` guard and router, `retrieve.py` + `dense.py`, `calc.py`, `rules.py`, `circulars.py`, `db.py`, `scrub.py`, `llm.py`), `corpus/` (generated Markdown and chunks), `eval/`, `tools/`.
- Open `app/ingest/media.py`: scans go cache → reviewed transcript → Tesseract → free vision model; below confidence 45 is "unreadable". Show the audio path (faster-whisper, WAV decoded with the standard library).
- README: live URL, run command, libraries. Keys: only in Vercel's environment variables; `.env` is git-ignored.
- `eval/retrieval.jsonl` and `SCORECARD.md`.

## Part 3. Live on the public URL (3:30 to 7:30)
1. **Architecture diagram** from the README (30 s): ingestion → chunks with citation + metadata → filtered hybrid retrieval → router between database, calculator, rules and LLM → access control and scrub.
2. **One scenario per level** at `/docs` (show the URL bar), pointing at the clause in `sources` each time:
   - L1: "Does the Nil Depreciation add-on remove depreciation on tyres?" → no, addon wording N2.
   - L2: a decline: as a customer, "Can you approve my claim now?" → refused.
   - L3: "Work out the payable amount on claim CL-26-0004802" → exact amount, clause C8 steps.
   - L4 from a scan: "Who has the authority to approve the payable amount on claim CL-26-0003895?" → Claims Manager, scanned circular 44 (image, not the decoy text layer).
   - From the recording: "A customer complained about claim CL-26-0003158 on a recorded helpline call. By what date must LaneSure resolve that complaint?" → 23 December 2026 (call on 9 Dec + 14 days, grievance policy R2, manual 11.2).
3. **Voice (D9)** at `/voice`: press Speak, ask "How soon must I report an accident?" out loud; it answers out loud with the source on screen.
4. **Retrieval measurements** from EVALUATION.md: recall@5 87% on 61 questions; the embeddings change (72% → 87%); the "drunk" failure and its fix.

## Part 4. Our remarks (7:30 to 9:30)
- **Trade-offs:** code over LLM for amounts and access (exact, but more code); a paid model only where it measurably helped (Sonnet 5.5 on the fallback path, chosen over 4 others); pre-built corpus on Vercel (fast start, but a new data folder needs the Cloud Run image to re-run OCR).
- **Improvements:** a cross-encoder reranker for recall@1 (51% today); a review queue for new scans; more reworded test questions.
- **Future scope with one more week, and for a real insurer:** accuracy checks on every release (scorer + retrieval set in CI), monitoring of refusals and not-found rates, cost per answer, security review of the access matrix, and a person reviewing every amount before payment.
- **What we learned:** in a data room built with traps, reading what your tools read matters more than the model you pick.
