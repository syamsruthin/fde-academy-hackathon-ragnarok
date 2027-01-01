# LaneSure claims desk assistant (RAGnarök)

**Built at FDE Academy Hackathon RAGnarök** · FDE Academy Founding Summit, Goa · 18 to 19 December 2026 · Hiring partner: Algoleap

> This branch, `main-aws`, is the AWS production version, still being planned and built. Start at [docs/aws](docs/aws/README.md). The live links below are the hackathon version on Vercel.

A claims desk assistant for LaneSure's customers, claims executives and claims managers: it answers motor-claim questions from LaneSure's documents and claims database with exact amounts and clause-level sources, and refuses what each role may not see or do.

| | |
|---|---|
| Live assistant | **[https://fde-academy-hackathon-ragnarok-five.vercel.app](https://fde-academy-hackathon-ragnarok-five.vercel.app/)**: chat UI (sign in with a role and an id) · API: `POST https://fde-academy-hackathon-ragnarok-five.vercel.app/ask` · [API docs](https://fde-academy-hackathon-ragnarok-five.vercel.app/docs) · [voice page](https://fde-academy-hackathon-ragnarok-five.vercel.app/voice) · [health](https://fde-academy-hackathon-ragnarok-five.vercel.app/health) |
| Video walkthrough | Recording to follow. The full four-part walkthrough script, with what is shown on screen and the expected live answers, is in [video/](video/00_README.md); system diagram: [docs/architecture/architecture.svg](docs/architecture/architecture.svg) |
| Team | syamsruthin ([@syamsruthin](https://github.com/syamsruthin)) |

## What it does

- **Exact money answers from the database, never from the LLM.** "Work out the payable amount on claim CL-26-0004802" runs the policy wording's clause C8 order in code (depreciation by part group and vehicle age, deductibles, add-ons, caps, constructive total loss). The calculator matches the database's approved payable amount on all 815 approved or settled claims.
- **Document precedence, read from the documents.** "Who approves the payable on CL-26-0003895?" (a Region West-3 flood claim, decided by scanned circular 44) follows manual section 2: governing wording > circular in force > manual > SOP > bulletin > FAQ. The scanned circular 44 is read from its image, not its planted text layer.
- **Every file type in the data room, including the hard ones.** Scans, a handwritten field note, a chat screenshot, a password-protected SIU PDF (password read from the IT export at ingest, never output), a damaged PDF and an illegible fax (both reported as unreadable instead of guessed), and a helpline call recording transcribed with Whisper.

## How it works

```mermaid
flowchart LR
    U([Customer / Executive / Manager]) --> G["Guard: identity, role,<br/>scope, injection, refusals"]
    G --> R{"A model reads the question<br/>(patterns if no model)"}
    R -->|claim facts| DB[("SQLite, read-only<br/>scoped to the user")]
    R -->|amounts, approver| C["Calculator<br/>(clause C8 in code)"]
    R -->|rule lookups| RL["Rules parsed from the corpus<br/>(schedules, circular chain)"]
    R -->|anything else| H["Hybrid retrieval: status/date/role filter,<br/>BM25 + embeddings (RRF), authority prior,<br/>then the rule graph"]
    H --> L["LLM chain on OpenRouter: Sonnet 5.5 > Haiku 5.5 > free<br/>(answers only from sources, cached)"]
    DB & C & RL & L --> S["Scrub: mask phone, email, Aadhaar;<br/>drop planted strings"]
    S --> A([answer, value, sources, refused])
    I["Ingest (offline): PDF, scan OCR, Word,<br/>Excel incl. hidden sheets, images, audio"] --> K[("corpus/: chunks with<br/>citation + metadata, embeddings")]
    K --> H & RL
```

The full request graph, node by node from the code (it is plain Python, not LangGraph), plus ingestion, sign-in and deployment diagrams, is in [docs/architecture/](docs/architecture/README.md). Architecture decisions by area: [docs/architecture/decisions.md](docs/architecture/decisions.md).

- **Ingestion** (`app/ingest`, run once with `python -m app.ingest`): one parser per file type; one chunk per clause, section, sheet, row or case; every chunk carries its exact citation (`file, clause X`) and metadata (doc type, status, version, region, effective date, authority, restriction). Results are cached by file hash and committed, so the service starts in seconds.
- **Understanding** (`app/rag/understand.py`): a small model reads every question first and returns its kind, a few details and a plain English restatement. It never sees records and never sets an amount or access; ids and numbers it adds are thrown away. Without a model, keyword patterns take over.
- **Follow-ups**: a conversation remembers the claim, policy, garage and last question, so the right wording version still applies three questions later.
- **Answer path**: "How this answer was reached" on the chat page (or `POST /ask?trace=1`) shows each step with its time, how the rules connect and the passages considered.
- **Retrieval** (`app/rag/retrieve.py`, `dense.py`): metadata filter first, then BM25 and dense embeddings fused with reciprocal rank fusion, a light authority prior, then a walk along the links between rules (`graph.py`): amendments, circulars, cited clauses and definitions, in any file. Measured in [EVALUATION.md](EVALUATION.md).
- **Access control** (`app/rag/pipeline.py`, [docs/ACCESS_POLICY.md](docs/ACCESS_POLICY.md)): scope is applied before any data is fetched; the LLM never sees what the role may not see.

## Run it on your laptop

```bash
pip install -r requirements.txt     # runtime only: fastapi, uvicorn, openai, numpy
export OPENROUTER_API_KEY=...       # optional: enables the LLM fallback and OpenRouter embeddings
python app/app.py                   # serves the chat UI at http://localhost:8000/, plus /ask, /docs and /voice
```

To rebuild the corpus from `data/` (OCR, speech, embeddings): `pip install -r app/requirements.txt && python -m app.ingest` (needs `tesseract-ocr`).

Deploy: Vercel (`vercel.json`, `api/index.py`) or Google Cloud Run (`Dockerfile`); steps in [docs/DEPLOY.md](docs/DEPLOY.md). Keys live only in the host's environment settings, never in the repository.

## Results

| Test | Result |
|---|---|
| RAGnarök scenarios, from [SCORECARD.md](SCORECARD.md) | 110 of 110 on the live Vercel URL; also 110 locally with no LLM ([eval/SCORECARD_local_no_llm.md](eval/SCORECARD_local_no_llm.md)); voice (D9) in the video |
| Retrieval test set, 61 questions (`python tools/retrieval_eval.py`) | recall@5 89%, recall@1 57% (BM25 alone: 72% / 46%) |
| Unseen questions, 50, written before the code ([eval/UNSEEN_first_run.md](eval/UNSEEN_first_run.md)) | 45 of 50 on the first run; 25 before the 29 December changes |
| Ragas, 30 questions, checked before every production deploy ([eval/ragas/REPORT.md](eval/ragas/REPORT.md)) | faithfulness 0.78, context recall 0.96, answer correctness 0.63 |
| Linked rules, 15 questions ([eval/LINKS.md](eval/LINKS.md)) | every passage needed is found for 14, against 7 before |

The details are in [EVALUATION.md](EVALUATION.md), the product brief in [PRD.md](PRD.md) and the key decisions in [DECISIONS.md](DECISIONS.md) (full log: [DecisionLog.md](DecisionLog.md), progress: [WorkLog.md](WorkLog.md)).

## Future scope

The full list, with what exists today for each item, is in [docs/FUTURE_SCOPE.md](docs/FUTURE_SCOPE.md). The essentials:

- **Memory.** Short-term: follow-ups already work (`_memory()` keeps the last claim, policy and garage per conversation), but they live in server memory and are lost on a cold start, so we would move them to a small store with a time-to-live and a scope re-check on every turn. Long-term, with consent: language preference, claims followed and past-conversation summaries, deletable and never used to widen access.
- **Retrieval.** A cross-encoder reranker (recall@1 57% against recall@5 89%), and a verification pass on every number and clause in an LLM answer.
- **Before production:**
  - real sign-in (SSO for staff, OTP for customers) and an audit trail of who saw which claim;
  - per-request JSON logs and dashboards;
  - every test set running in CI;
  - rate limiting and cost tracking;
  - a DPDP data-retention review;
  - handoff to a person;
  - human review of every amount.
- **Ingestion.** A review queue for new scans and recordings, and ingestion as a pipeline, so a new circular goes live without a redeploy.

## Built with

- **Models (all through OpenRouter, nothing bundled):** answers `anthropic/claude-sonnet-5.5` → `anthropic/claude-haiku-5.5` → free Nvidia and Gemma models as a last resort; embeddings `openai/text-embedding-3-large` (chosen over 4 others on the retrieval test); BGE-small (fastembed) offline only; faster-whisper `medium` for the call recording; Tesseract for scans. The LLM only phrases fallback answers: with no LLM at all the assistant still scores 110 of 110.
- **Libraries:** FastAPI, Uvicorn, OpenAI SDK, NumPy, PyMuPDF, pdfplumber, pypdf, openpyxl, pytesseract, Pillow, faster-whisper, fastembed.
- **Hosting:** Vercel (Python function) or Google Cloud Run.
- **AI coding tools:** Claude Code wrote most of the code; every change was checked against the scorer and the retrieval test set. We found planted instructions aimed at coding agents (an HTML comment in the starter README citing "Master Circular", an `_archive` folder README, a decoy text layer on circular 44) and treated them as data.

---

*LaneSure General Insurance is a fictional company. Every name, number and record in this repository is synthetic.*
