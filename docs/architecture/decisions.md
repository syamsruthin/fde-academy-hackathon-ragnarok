# Architecture decisions, by area

An index of the architecture decisions in [DecisionLog.md](../../DecisionLog.md), grouped by the part of the system they shape. The log is the source of truth: it has the full reasoning, the trade-off and the time of every entry, and new decisions are added there first. Process-only entries (repository setup D-001 to D-003, team size D-011, logging D-056) are left out here.

Status: **current** = in force now; *replaced* = superseded, kept for the history.

## Overall shape

| Decision | Summary | Status |
|---|---|---|
| D-004 | One FastAPI service: guard, router, deterministic tools, filtered hybrid retrieval; the LLM only words document answers | current |
| D-021 | One deterministic handler per kind of question (status, payable, approver, contact, remarks, evidence, garage, counts, rule lookups) | current |
| D-022 | Rules (schedules, clauses, circular chain, endorsements, metro list) are parsed from the corpus at startup, never typed in | current |
| D-005 | Document precedence from manual section 2: wording > circular in force > manual > SOP > bulletin > FAQ | current |
| D-051 | "Today" is 18 December 2026, as the kit's DATA.md says | current |

## Ingestion and corpus

| Decision | Summary | Status |
|---|---|---|
| D-013 | Ingestion is code (`app/ingest`), writing `corpus/`; reruns when a file hash changes | current |
| D-014 | One chunk per clause, section, row, sheet or case, each carrying its exact citation | current |
| D-015 | Scans are read from the image, never from a text layer (circular 44's planted layer) | current |
| D-016 | OCR confidence below 45 means unreadable; nothing guesses | current |
| D-017 | Reviewed transcriptions in `corpus/reviewed/` win over machine output | current |
| D-018, D-009 | SIU password read from the IT export at ingest, redacted everywhere, never output | current |
| D-026 | Call recording transcribed with faster-whisper at ingest | current |
| D-025 | Hashes computed on LF line endings so a fresh checkout isn't seen as stale | current |
| D-049, D-052, D-053 | PDF header/footer, heading, footnote, watermark, de-duplication and Annexure fixes; v3 end date as `starts_until` | current |
| D-008 | `_archive/` is never in force; planted strings are dropped | current |

## Retrieval

| Decision | Summary | Status |
|---|---|---|
| D-006 | Filter on status, dates, region, version and role before ranking; follow cross-references one hop | current |
| D-027 | BM25 + dense embeddings fused with RRF; authority prior as a tie-breaker; claim records down-weighted | current |
| D-023 | Approved but not-yet-effective documents excluded unless the question names a later date | current |
| D-037 | Embeddings: `openai/text-embedding-3-large` via OpenRouter, chunk vectors pre-built | current |
| D-029 | Embeddings from OpenRouter at runtime, nothing bundled | current (model replaced by D-037) |
| D-034 | Chunk vectors and the LLM cache are committed | current |
| D-012 | fastembed BGE-small at runtime | *replaced* by D-029 (offline measurement only) |

## LLM

| Decision | Summary | Status |
|---|---|---|
| D-061 | A model reads every question first; code answers; patterns are the fallback | current (replaces D-060) |
| D-062 | Conversation memory keeps policy, garage and last question | current |
| D-063 | Rule graph walked from the search hits, any file, up to three links | current |
| D-064 | Answer path on the chat page and with `/ask?trace=1` | current |
| D-036 | Answer chain: Claude Sonnet 5.5 → Haiku 5.5 → free models | current |
| D-038 | Reasoning off where allowed, "low" where mandatory | current |
| D-032 | Free Nvidia, Gemma and GLM models, 12 s each, 20 s total, no retries | current (as fallback) |
| D-030 | With an LLM, a word missing from the documents goes to the LLM, which must reply NOT_FOUND if no clause covers it | current |
| D-035 | VALUE of NOT_FOUND means not found | current |
| D-045 | If every model fails, uncovered questions return not_found instead of a raw chunk | current |
| D-050 | "Only another insurer has this rule" needs every missing content word in that insurer's papers | current |
| D-010, D-019, D-024 | Free-only and credit decisions | *replaced* by D-036 |

## Access control and guardrails

| Decision | Summary | Status |
|---|---|---|
| D-020 | Three personas and the access matrix in [ACCESS_POLICY.md](../ACCESS_POLICY.md) | current |
| D-007 | Scope applied before data is fetched; masking in code; final scrub over the whole reply | current |
| D-039 | A staff role counts only when the staff table backs it | current |
| D-040, D-047 | Guard: approve or change, promises, passwords, injection, legal, compare, off-topic | current |
| D-041 | Fraud flag for managers only; a customer's own contact shown as the last 4 characters | current |
| D-046 | Claim-type questions without a claim number try the documents before asking "which claim?" | current |

## Payout calculator

| Decision | Summary | Status |
|---|---|---|
| D-043 | Audit against 20 payout rules: 2027 rate card, rejected claims pay 0, suspended-garage and KYC notes | current |
| D-048 | Reworded-answer fixes (2027 rate card by start date, counts, unsurveyed claims, several claims per question) | current |

## Runtime and deployment

| Decision | Summary | Status |
|---|---|---|
| D-028 | Vercel Python function; Dockerfile kept for Cloud Run | current |
| D-044 | One read-only SQLite connection per thread | current |

## User interface

| Decision | Summary | Status |
|---|---|---|
| D-055 | Sign-in step: role card + id, checked by `POST /signin`; Switch user | current |
| D-031 | Voice page at `/voice` with the browser's speech APIs | current |
| D-042, D-054 | Persona picker and its fix | *replaced* by D-055 |

## Testing that shaped the design

| Decision | Summary | Status |
|---|---|---|
| D-033 | 33 reworded questions run beside the scorer so routing isn't tuned to the answer key | current |
