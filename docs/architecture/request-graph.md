# Request graph: what happens to one question

**This app does not use LangGraph** (or LangChain). The graph below is plain Python: each box is a function in `app/rag/`, and each arrow is an `if` in `pipeline.ask()` (`app/rag/pipeline.py`). We kept it as code on purpose:

- every route is deterministic and testable, which the scorer needs (exact money to ±₹1, exact statuses, refusals);
- the LLM is only one node near the end (document questions), so a graph framework would add dependencies to the Vercel function without removing any code;
- with no LLM at all the same graph still scores 110 of 110.

**Clear view as images:** each graph below is also an SVG in [graphs/](graphs/) (rendered from the same Mermaid with mermaid-cli): [1-request](graphs/1-request.svg), [2-document-qa](graphs/2-document-qa.svg), [3-retrieval](graphs/3-retrieval.svg), [4-llm-chain](graphs/4-llm-chain.svg), [5-sign-in](graphs/5-sign-in.svg), [6-ingestion](graphs/6-ingestion.svg), [7-deployment](graphs/7-deployment.svg).

If we moved to LangGraph later, each node here would map one-to-one onto a LangGraph node and each `if` onto a conditional edge; the state would be `{question, user, role, claim_no, intent, memory}`.

## 1. Whole request, `POST /ask`

Full-size image: [graphs/1-request.svg](graphs/1-request.svg)

```mermaid
flowchart TD
    IN(["POST /ask<br/>question, user {id, role}, conversation_id"]) --> ROLE["effective_role()<br/>staff role only if the staff table backs it,<br/>else customer"]
    ROLE --> GUARD{"guard()<br/>legal, approve or change, promise,<br/>password, injection, compare, off-topic"}
    GUARD -- matches --> REFUSE["refuse()<br/>polite decline, refused = true"]
    GUARD -- clear --> MANY{"more than one<br/>claim number?"}
    MANY -- yes --> SPLIT["ask_many()<br/>answer each claim on its own,<br/>each with its own access check"] --> SCRUB
    MANY -- no --> MEM["_memory()<br/>last claim and intent for<br/>user id + conversation_id"]
    MEM --> INTENT["intent()<br/>status, payable, approver, contact, remarks,<br/>paid, fraud, siu, count, garage_status,<br/>labour_rate, ... or doc_rule"]
    INTENT --> CLAIMQ{"claim number<br/>in question or memory?"}

    CLAIMQ -- "no, but a claim-type intent" --> GENERAL{"general rule question?<br/>try the documents first"}
    GENERAL -- answered --> SCRUB
    GENERAL -- "not answered" --> WHICH{"role"}
    WHICH -- "customer with 1 open claim" --> SCOPE
    WHICH -- "customer with several" --> ASK1["Which claim do you mean?<br/>lists their own claims"] --> SCRUB
    WHICH -- staff --> ASK2["Which claim do you mean?"] --> SCRUB

    CLAIMQ -- yes --> EXISTS{"db.claim()<br/>exists?"}
    EXISTS -- no --> NF["not_found"] --> SCRUB
    EXISTS -- yes --> SCOPE{"scope_claim()<br/>own claim, staff,<br/>or written authorisation"}
    SCOPE -- no --> REFUSE
    SCOPE -- "authorisation only" --> AUTHQ{"status or payable?"}
    AUTHQ -- no --> REFUSE
    AUTHQ -- yes --> HANDLERS
    SCOPE -- yes --> HANDLERS["Claim handlers h_*()<br/>status, payable (calculator), approver,<br/>contact (masked by role), remarks, paid,<br/>odometer, referral, chat time, survey type,<br/>intimation check, letter ids, fax, SIU, fraud"]
    HANDLERS --> SCRUB

    CLAIMQ -- "no claim, other intents" --> OTHER{"intent"}
    OTHER -- "count, customer about others" --> REFUSE
    OTHER -- "count, staff" --> COUNT["h_count()<br/>SQL over claims"] --> SCRUB
    OTHER -- garage_status --> GAR["h_garage()<br/>garage events: joined,<br/>suspended, back in"] --> SCRUB
    OTHER -- labour_rate --> LAB["h_labour()"] --> SCRUB
    OTHER -- "doc_rule / anything else" --> DOCQA["docqa.answer()<br/>see graph 2"] --> SCRUB

    REFUSE --> SCRUB
    SCRUB["scrub.clean()<br/>mask phone, email, Aadhaar by role;<br/>drop planted strings"] --> OUT(["answer, value, sources, refused"])
```

Data the handlers read: SQLite (read-only, one connection per thread, `app/rag/db.py`), the payout calculator (`app/rag/calc.py`, clause C8 order), rules parsed from the corpus at startup (`app/rag/rules.py`, `circulars.py`), and claim evidence chunks (letters, chat screenshot, fax, SIU cases).

## 2. Document questions, `docqa.answer()`

Full-size image: [graphs/2-document-qa.svg](graphs/2-document-qa.svg)

```mermaid
flowchart TD
    Q(["question, user, role"]) --> RULES{"Rule tools, in order<br/>intimation time limit, depreciation,<br/>grievance, deductible, towing,<br/>consumables, NCB, engine protect,<br/>photo limit, update interval"}
    RULES -- "one answers" --> OUT(["reply"])
    RULES -- none --> DOMAIN{"motor-claims words?"}
    DOMAIN -- "no, and words found nowhere" --> OFF["decline: off-topic"] --> OUT
    DOMAIN -- yes --> MISS{"words in no LaneSure document?"}
    MISS -- "only another insurer has them" --> OTHERINS["not_found:<br/>only another insurer's document<br/>has this rule (manual 2.7)"] --> OUT
    MISS -- "yes and no LLM" --> NOGUESS["not_found: won't guess"] --> OUT
    MISS -- "no, or LLM available" --> RET["retrieve.search()<br/>see graph 3"]
    RET -- "no hits" --> NF["not_found"] --> OUT
    RET -- hits --> LLMQ{"LLM key set?"}
    LLMQ -- yes --> LLM["llm.complete()<br/>see graph 4<br/>answer only from the sources,<br/>VALUE and SOURCE lines"]
    LLM -- "NOT_FOUND" --> NF
    LLM -- answer --> CITE["value + cited source first"] --> OUT
    LLM -- "every model failed" --> FALLBACK
    LLMQ -- no --> FALLBACK["No-LLM fallback<br/>top chunk if it holds most key words;<br/>Annexure rows defer to the section they cite"] --> OUT
```

## 3. Retrieval, `retrieve.search()`

Full-size image: [graphs/3-retrieval.svg](graphs/3-retrieval.svg)

```mermaid
flowchart LR
    Q(["query, role"]) --> F["visible()<br/>drop draft, withdrawn, lapsed,<br/>superseded, other-insurer, archive,<br/>restricted for this role"]
    F --> BM["BM25 over<br/>clause chunks"]
    F --> DE["Dense scores<br/>text-embedding-3-large via OpenRouter<br/>(pre-built chunk vectors)"]
    BM --> RRF["Reciprocal rank fusion<br/>top 40 of each, 1 / (60 + rank)"]
    DE --> RRF
    RRF --> PRI["Authority tie-break<br/>wording > circular > manual > SOP > bulletin > FAQ;<br/>claim records x0.5 unless the question is about one"]
    PRI --> TOP["top k = 6"] --> XR["follow_refs()<br/>one hop along 'see section 7.3',<br/>'as amended by E-05'"] --> OUT(["ranked chunks with citation"])
```

## 4. LLM chain, `llm.complete()`

Full-size image: [graphs/4-llm-chain.svg](graphs/4-llm-chain.svg)

```mermaid
flowchart LR
    P(["system + user prompt"]) --> C{"cache hit?<br/>prompt hash, corpus/llm_cache.jsonl<br/>+ in-memory"}
    C -- yes --> OUT(["text"])
    C -- no --> M1["anthropic/claude-sonnet-5.5"]
    M1 -- "fail or empty" --> M2["anthropic/claude-haiku-5.5"]
    M2 -- "fail or empty" --> M3["free Nvidia Nemotron models"]
    M3 -- "fail or empty" --> M4["free Gemma, GLM"]
    M4 -- "all fail" --> NONE(["None: caller uses the no-LLM fallback"])
    M1 & M2 & M3 & M4 -- text --> SAVE["save to cache"] --> OUT
```

Each model gets 12 s, the whole chain 20 s, no SDK retries. Reasoning is turned off where the model allows it, or set to "low" where it is mandatory (DecisionLog D-032, D-036, D-038). `LLM_CHAIN` in the environment overrides the chain.

## 5. Sign-in, `POST /signin` (chat page only)

Full-size image: [graphs/5-sign-in.svg](graphs/5-sign-in.svg)

```mermaid
sequenceDiagram
    participant U as Chat page
    participant S as /signin
    participant DB as SQLite
    participant A as /ask
    U->>S: role + id
    S->>DB: customers / staff lookup
    alt id fits the role
        S-->>U: ok, display name (staff only)
        U->>A: question + {id, role} + conversation_id
        A-->>U: answer, value, sources, refused
    else mismatch or unknown
        S-->>U: error explaining why
    end
```

`/signin` is a convenience check for the demo, not authentication. `/ask` applies `effective_role()` and the scope checks on every question whatever the page sends.

## 6. Offline ingestion, `python -m app.ingest`

Full-size image: [graphs/6-ingestion.svg](graphs/6-ingestion.svg)

```mermaid
flowchart LR
    D[("data/: 107 files")] --> T{"file type"}
    T -- "text PDF" --> PDF["pdf.py<br/>running header/footer removal,<br/>clause split, footnotes, Annexure rows"]
    T -- "scan / image" --> MED["media.py<br/>OCR from the image, not the text layer;<br/>confidence < 45 = unreadable"]
    T -- "Word, Excel" --> OFF["office.py<br/>hidden sheets included"]
    T -- "protected PDF" --> SIU["password read from the IT export,<br/>redacted from every chunk"]
    T -- "audio" --> WAV["faster-whisper transcript"]
    T -- "md, csv, txt" --> TXT["textfiles.py"]
    REV[("corpus/reviewed/<br/>checked transcripts win")] --> META
    PDF & MED & OFF & SIU & WAV & TXT --> META["meta.py<br/>doc type, status, version, dates,<br/>region, authority, restriction;<br/>Aadhaar masked"]
    META --> CH[("corpus/chunks.jsonl<br/>753 chunks with citation")]
    CH --> EMB[("embeddings-openrouter.npy<br/>753 x 3072")]
```

## 7. Deployment

Full-size image: [graphs/7-deployment.svg](graphs/7-deployment.svg)

```mermaid
flowchart LR
    GH["GitHub main"] -- "every push" --> V["Vercel build<br/>api/index.py, vercel.json"]
    V --> FN["Python function, 60 s cap, 1 GB<br/>bundles app/, corpus/, data/"]
    FN -- "OPENROUTER_API_KEY<br/>(env var only)" --> OR["OpenRouter<br/>answers + query embeddings"]
```
