# Handoff: state at 12:30 AM IST, 19 Dec 2026

## Where things stand
- Local scorer **110 of 110** with no LLM. Retrieval test set (61 questions): recall@5 87%, recall@1 51% (`python tools/retrieval_eval.py --ablate`).
- E5 call recording transcribed (reviewed transcript in `corpus/reviewed/0d3e…json`).
- Startup about 1 s (LF-stable hashes). Runtime needs only `requirements.txt` (fastapi, uvicorn, openai, numpy).
- Vercel files ready: `api/index.py`, `vercel.json`, `.vercelignore`. Cloud Run `Dockerfile` kept. Steps: [DEPLOY.md](DEPLOY.md).
- Docs written: README, PRD, DECISIONS, EVALUATION, TEAM, [VIDEO_SCRIPT.md](VIDEO_SCRIPT.md). Voice page at `/voice`.
- Free models only (D-024). Decisions to D-031 in DecisionLog.md.

## Next, in a session that has OPENROUTER_API_KEY
1. Smoke-test `app.rag.llm.complete` on the free chain; check latency under 25 s.
2. Build OpenRouter chunk vectors: `EMBED_BACKEND=openrouter python -c "from app.rag import dense; dense.matrix('openrouter')"` → commits `corpus/embeddings-openrouter.npy`; re-run `EMBED_BACKEND=openrouter python tools/retrieval_eval.py` and put the numbers in EVALUATION.md.
3. Test reworded questions through the LLM fallback (e.g. "Is damage while driving drunk covered?" → clause E2; "electric car deductible" must stay not_found). Re-run the scorer: must stay 110.
4. Commit `corpus/llm_cache.jsonl` after the runs so the deployed app reuses answers.
5. After the user deploys on Vercel: run the scorer against the live URL, commit `SCORECARD.md`, add URL to README and WorkLog "Deploys".
