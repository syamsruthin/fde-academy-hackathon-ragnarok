# Decision log

The six decisions that shaped the build. Every decision, with time and status, is in [DecisionLog.md](DecisionLog.md); the architecture decisions grouped by area are in [docs/architecture/decisions.md](docs/architecture/decisions.md), and the diagrams in [docs/architecture/](docs/architecture/README.md).

## Decision 1: Code decides amounts, access and values; the LLM only answers rule questions from retrieved sources
- **Context:** the scorer compares `value` exactly (±₹1 on amounts) and fails a whole reply on one leaked phone number; free models are slow, rate-limited and can be talked into things by planted text.
- **Options:** (a) one RAG prompt for everything; (b) LLM with tool calls; (c) a router to deterministic tools (database, calculator, rule lookups) with retrieval + LLM as the fallback.
- **Chosen because:** (c) scores 110 of 110 locally with no LLM at all, and the calculator matches the database's approved payable on all 815 approved or settled claims. LLM calls drop to the questions no tool covers.
- **Trade-off:** more code; a brand-new kind of question falls to retrieval + LLM, which is less exact.
- **Revisit when:** the hidden test set shows many unseen question types failing on the fallback path.

## Decision 2: Rules are read from the corpus at startup, never typed into the code
- **Context:** the hidden test may swap the data folder; hand-typed numbers would silently go stale.
- **Options:** hard-code schedules and limits; or parse them from the documents (Schedule A/B, C4A, C7, F1, SOP 5, circular chain, endorsements).
- **Chosen because:** a changed document changes the answer, and precedence (manual section 2) is applied to what the documents actually say.
- **Trade-off:** parsers depend on table shapes; a reshaped table needs a parser fix.
- **Revisit when:** a parser self-check fails on a new data folder.

## Decision 3: Hybrid retrieval with metadata filters first, then BM25 + embeddings fused by RRF
- **Context:** questions use other words than the documents ("drunk" vs "alcohol", "zero dep" vs "Nil Depreciation"), and clause IDs need exact matches.
- **Options:** BM25 only; dense only; hybrid with reciprocal rank fusion.
- **Chosen because:** on our 61-question set, adding embeddings lifted recall@5 from 72% to 87% and recall@1 from 46% to 51% ([EVALUATION.md](EVALUATION.md)). Filters on status, effective date and role run before ranking, so stale or restricted text never reaches the LLM.
- **Trade-off:** one embedding call per new question (`text-embedding-3-large` on OpenRouter, cached).
- **Revisit when:** recall@1 matters more (a cross-encoder reranker is the next step).

## Decision 4: Read every non-text file once at ingest, review the hard ones, commit the result
- **Context:** scans, handwriting, a chat screenshot and a call recording decide several scenarios; OCR misreads ₹ and handwriting, and circular 44 has a planted text layer (₹1,60,000) that differs from its image (₹1,00,000).
- **Options:** read at query time with a vision/audio model; or read at ingest, cache by file hash, and store reviewed transcriptions that win over machine output.
- **Chosen because:** answers become deterministic and fast; the runtime needs no OCR or speech model, so it fits a small serverless function. Illegible pages (OCR confidence below 45) are marked unreadable instead of guessed (manual 2.8).
- **Trade-off:** five transcriptions were checked by hand; a new unseen file goes OCR → free vision model.
- **Revisit when:** files arrive continuously (then a review queue replaces hand checks).

## Decision 5: A measured paid model for the fallback path, free models as the last resort
- **Context:** the organisers confirmed paid OpenRouter models are allowed (we first built on free models only). Budget is about $10 of credit. Free models were often rate-limited (429) or returned empty text from reasoning.
- **Options:** stay free; Claude Haiku 5.5; Claude Sonnet 5.5; Gemini 3.8 Flash; DeepSeek V4 Flash. Each was run on all 53 scenario questions and 33 reworded ones.
- **Chosen because:** Sonnet 5.5 was the only model with 110 of 110, 33 of 33 and correct reasoning on new questions (it found the flood clause C1 for a basement-flood question that others declined), in about 2 s and about $0.007 a call. The LLM only runs on questions the rule paths don't cover, and answers are cached.
- **Trade-off:** a small cost per new question; Haiku 5.5 and the free models follow in the chain if Sonnet fails.
- **Revisit when:** the credit runs low (switch the chain head to Haiku 5.5 with `LLM_CHAIN`).

## Decision 6: Deploy on Vercel with a runtime that holds no models
- **Context:** the assistant must stay up until 11 AM at a public URL; heavy OCR and speech libraries make containers slow to start.
- **Options:** Google Cloud Run container (Dockerfile kept); Vercel Python function.
- **Chosen because:** the corpus, transcripts and embeddings are pre-built, so the runtime is FastAPI + NumPy + the OpenAI SDK and starts in about a second; embeddings and answers come from OpenRouter models.
- **Trade-off:** if the data folder changes, the function cannot re-run OCR; the Cloud Run image can.
- **Revisit when:** the hidden test swaps the data folder at runtime.
