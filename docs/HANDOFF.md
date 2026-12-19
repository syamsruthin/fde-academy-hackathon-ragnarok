# Handoff: state at 12:30 AM IST, 19 Dec 2026

## Where things stand
- Local scorer **110 of 110** with no LLM. Retrieval test set (61 questions): recall@5 87%, recall@1 51% (`python tools/retrieval_eval.py --ablate`).
- E5 call recording transcribed (reviewed transcript in `corpus/reviewed/0d3e…json`).
- Startup about 1 s (LF-stable hashes). Runtime needs only `requirements.txt` (fastapi, uvicorn, openai, numpy).
- Vercel files ready: `api/index.py`, `vercel.json`, `.vercelignore`. Cloud Run `Dockerfile` kept. Steps: [DEPLOY.md](DEPLOY.md).
- Docs written: README, PRD, DECISIONS, EVALUATION, TEAM, [VIDEO_SCRIPT.md](VIDEO_SCRIPT.md). Voice page at `/voice`.
- Free models only (D-024). Decisions to D-031 in DecisionLog.md.

## Done at 12:40 AM IST (thread "Test claims assistant with OpenRouter LLM")
- LLM smoke test passed on free models; chain reordered, reasoning off (D-032). Slowest scenario answer 2.4 s.
- OpenRouter chunk vectors committed (recall@5 87%, recall@1 52%); app picks them automatically when the key is set (D-034).
- Reworded questions: 33 of 33 with LLM, 30 of 33 without ([eval/REWORDED.md](../eval/REWORDED.md)).
- Scorer: 110 of 110 with LLM ([eval/SCORECARD_local_llm.md](../eval/SCORECARD_local_llm.md)) and without it.

- 1:15 AM: paid models allowed. Answers now Sonnet 5.5 (Haiku 5.5, then free models as fallback), embeddings text-embedding-3-large (D-036, D-037). Still 110 of 110 and 33 of 33.
- 1:30 AM: guardrail matrix 44 of 44 after fixes (D-039 to D-041); chat UI at `/` (D-042).
- 1:38 AM: payout calculator audited against 20 rules, 48 of 48 checks ([PAYOUT_RULES.md](PAYOUT_RULES.md), D-043).
- 2:48 AM: all 45 pack scenarios validated ([SCENARIO_VALIDATION.md](../eval/SCENARIO_VALIDATION.md)); ingest fix for the other insurer's wording (D-049).
- 3:00 AM: ingestion issues list validated and fixed ([INGESTION_AUDIT.md](INGESTION_AUDIT.md), D-052, D-053).
- 3:10 AM: live on Vercel at https://fde-academy-hackathon-ragnarok-five.vercel.app; live scorecard 110 of 110 ([SCORECARD.md](../SCORECARD.md)). Pushes to main now deploy automatically.
- 3:35 AM: chat page opens on a sign-in step (role + id, `POST /signin`, D-055).
- 4:15 AM: architecture docs organised in [docs/architecture/](architecture/README.md): full request graph from the code (plain Python, not LangGraph), system diagram (`architecture.svg`), decisions by area.

## Next
1. Record the video ([VIDEO_SCRIPT.md](VIDEO_SCRIPT.md)).
