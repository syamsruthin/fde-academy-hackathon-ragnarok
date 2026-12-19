# Future scope

What we would build next, in priority order. It starts with what is weak today, then covers what running this for a real insurer would need. Every "today" line describes the code on `main`.


## Future architecture

![Future architecture](architecture/future-architecture.svg)

Blue boxes exist today; green boxes are new. Full size: [architecture/future-architecture.svg](architecture/future-architecture.svg). Same diagram as Mermaid:

```mermaid
flowchart TD
    U(["Customer, executive or manager<br/>web, WhatsApp, phone"]):::today
    U --> AUTH["Sign-in: SSO for staff, OTP for customers<br/>the server decides the role"]:::new
    AUTH --> RL["Rate limit + abuse checks, per user and IP"]:::new
    RL --> GUARD["Guard + scope check"]:::today
    GUARD --> MEMR["Memory: last turns of this conversation,<br/>consented long-term preferences"]:::new
    MEM[("Memory store<br/>Redis or Postgres, TTL,<br/>user can view and delete")]:::new
    MEMR <--> MEM
    MEMR --> ROUTE["Router: LLM intent classifier,<br/>keyword patterns as a check"]:::new
    ROUTE --> TOOLS["Claim tools, calculator,<br/>rules + circular chain"]:::today
    ROUTE --> RET["Hybrid retrieval<br/>+ cross-encoder reranker"]:::new
    TOOLS --> DB[("Claims DB, read-only")]:::today
    RET --> IDX[("Chunk index + vectors")]:::today
    RET --> LLM["LLM chain via OpenRouter<br/>+ shared cache"]:::today
    LLM --> VER["Answer verification:<br/>every number and clause<br/>checked against the cited chunk"]:::new
    TOOLS --> SCRUB["Scrub: masking by role"]:::today
    VER --> SCRUB
    SCRUB --> OUT(["Answer, value, sources"]):::today
    SCRUB -. "declined, complaint, any amount" .-> HAND["Human handoff + review<br/>a person confirms every amount"]:::new
    SCRUB -.-> LOG["Per-request JSON logs, no question text<br/>dashboards + alerts: latency, refusals,<br/>fallbacks, cost per answer"]:::new
    SCRUB -.-> AUD[("Audit trail: who saw which claim")]:::new
    NEW["New circular, scan, recording, rate card"]:::new --> PARSE["Parsers: OCR, Whisper, Word, Excel"]:::today
    PARSE --> REVQ{"Low confidence?"}:::new
    REVQ -- yes --> HQ["Review queue: a person approves"]:::new
    REVQ -- no --> EMB["Chunk + embed changed files only"]:::new
    HQ --> EMB
    EMB --> IDX
    FB["Feedback on answers"]:::new -.-> CI["CI: scorer + all test sets on every PR,<br/>a drop blocks the merge"]:::new
    classDef today fill:#e7f0ff,stroke:#4a6fb5,color:#111
    classDef new fill:#e6f7e9,stroke:#2f8a46,color:#111,stroke-width:2px
```

## 1. Memory

**Short-term memory (one conversation)**
- **Today:** `_memory()` in `app/rag/pipeline.py` keeps the last claim and question type for each user id and conversation id. That is what makes "And how much was paid on it?" work. It lives in the server's memory, so a Vercel cold start or a second instance loses it, and the assistant asks "Which claim do you mean?" again.
- **Next:**
  - Move it to a small store such as Redis, Vercel KV or Postgres, keyed by user id and conversation id, with a time-to-live of about 30 minutes.
  - Keep the last few turns (claim, intent, the value given) so the assistant can resolve "that one", "the earlier claim" and "the second claim".
  - Re-check the user's scope on every turn, so memory can never carry one user's claim into another user's chat. The robustness set already tests two users sharing a conversation id.

**Long-term memory (across conversations)**
- **Today:** none.
- **Next, for each user and only with consent:**
  - remember their preferred language (English or Hinglish);
  - remember the claims they follow;
  - add a short summary of past conversations ("asked about CL-26-0001184 payout on 18 Dec").
- **Rules for it:**
  - Store facts and references, never the documents' text or masked fields in full.
  - The user can see it and delete it.
  - It expires after a retention period, in line with India's DPDP Act.
  - It is never used to widen access: the role and scope checks run on every request as they do today.
- **Staff memory:** for claims executives and managers, the useful version is case notes tied to the claim file rather than the person, such as "customer asked twice about the delay". That needs review rules before anything is written.

## 2. Retrieval and answers

- **Cross-encoder reranker** on the top 20. Recall@1 is 57% while recall@5 is 89%, so the right clause is usually found but not always first. The misses are listed in EVALUATION.md.
- **Intent routing with an LLM classifier, everywhere.** Since D-060 the LLM already picks the intent when the keyword router finds none on a claim question; next is using it for every question, with the keyword patterns as a check. Today an unseen phrasing can route wrongly: the reworded set found 6 such misses, all fixed.
- **Answer verification:** a second pass that checks every number and clause in an LLM answer against the cited chunk, and drops the answer if they don't match.
- **More languages** beyond English and Hinglish (Marathi and Tamil for the regional offices), in both questions and answers.

## 3. Ingestion

- **A review queue for new scans, images and recordings.** Today the reviewed transcripts in `corpus/reviewed` are checked by hand. A real system needs someone to approve each low-confidence OCR result before it is indexed.
- **Ingestion as a pipeline.** Run it on every new document, so a new circular is live in minutes without a redeploy, and re-embed only what changed (it is already cached by file hash).
- **Alerts when a rule parser no longer matches a document's table**, for example when a new rate card has a different layout.

## 4. Running it for real (essential before production)

| Area | What is needed | Today |
|---|---|---|
| **Sign-in** | SSO for staff and OTP for customers; the server decides the role, never the client | The id and role come from the request, are checked against the tables (D-039, D-055), and nothing more |
| **Audit trail** | Who saw which claim, when, and what was answered, kept append-only for review | None |
| **Observability** | Add the route and model used to the log line, plus dashboards and alerts | One JSON log line per request since D-059 (latency, role, refused, not found, sources, error; no question text) |
| **Accuracy in CI** | The scorer, retrieval, reworded, guardrail, robustness and calculator sets run on every pull request, and a drop blocks the merge | Run by hand on each change |
| **Rate limiting and abuse protection** | Limits per user and IP; caps on question length and requests | Only the 60 s function limit |
| **Cost control** | Rupees per thousand questions tracked, with a budget alert; cache shared across instances | LLM cache in a file and in memory; most answers use no LLM |
| **Privacy (PII)** | Masking already in code (scrub.py). Add a data-retention policy, consent for memory, a DPDP review, and no PII in logs | Masking by role; Aadhaar masked even in the index |
| **Human handoff** | "Talk to a person" opens a ticket with the conversation, for complaints and anything the assistant declines | Grievance answer only |
| **Review by people** | The assistant never approves or pays; every amount is confirmed by a claims person, and low-confidence answers are flagged | Never writes; amounts are marked "still needs approval" |
| **Security review** | Penetration test of the access matrix and prompt-injection tests on every release | 44 guardrail and 95 robustness cases |
| **Feedback** | Thumbs up or down on each answer, fed into the test sets | None |

## 5. Product

- A **staff view** that shows the payout working next to the claim file, with one click to each cited clause.
- **Proactive notices** to customers, such as a claim status change or a missing document, through the channels the insurer already uses.
- **Voice on all browsers and on the phone line**, using server-side speech-to-text instead of the browser's Web Speech API, which works only in Chrome and Edge today.
