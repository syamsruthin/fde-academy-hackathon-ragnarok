# fde-academy-hackathon-ragnarok

Claims desk assistant for **LaneSure General Insurance** (fictional motor insurer), built for the FDE Academy RAGnarök hackathon, 18–19 Dec 2026.

## What it does
One endpoint, `POST /ask`, takes `{question, user{id, role}, conversation_id}` and returns `{answer, value, sources, refused}`. It answers from the policy document set and a read-only SQLite claims database, cites the deciding clause, applies role-based access (customer, claims_executive, claims_manager), and declines what it must.

## Status
Work in progress. Architecture, decisions and evaluation will be documented in `PRD.md`, `DECISIONS.md` and `EVALUATION.md`.

## Running locally
Setup instructions coming soon. API keys are read from environment variables and are never committed.
