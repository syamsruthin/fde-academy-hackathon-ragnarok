# Architecture

Everything about how the LaneSure claims desk assistant is built, in one place.

| File | What it shows |
|---|---|
| [request-graph.md](request-graph.md) | The full graph of one request, node by node from the code: identity, guard, router, claim handlers, document Q&A, retrieval, LLM chain, scrub. Also sign-in, offline ingestion and deployment. All diagrams are Mermaid and render on GitHub. |
| [architecture.svg](architecture.svg) | The one-page system diagram used in the video (SVG, renders on GitHub). |
| [future-architecture.svg](future-architecture.svg) | The target architecture with the future-scope items (green = new, blue = today); explained in [docs/FUTURE_SCOPE.md](../FUTURE_SCOPE.md). |
| [decisions.md](decisions.md) | The architecture decisions from [DecisionLog.md](../../DecisionLog.md), grouped by area, with what is current and what was replaced. |

Related:

- [DECISIONS.md](../../DECISIONS.md): the submission write-up of the key decisions.
- [docs/plan/PLAN.md](../plan/PLAN.md): the original HLD and LLD written before the build (some choices there were later changed; `decisions.md` says which).
- [docs/ACCESS_POLICY.md](../ACCESS_POLICY.md): personas and the access matrix.
- [docs/PAYOUT_RULES.md](../PAYOUT_RULES.md) and [docs/INGESTION_AUDIT.md](../INGESTION_AUDIT.md): rule-by-rule audits of the calculator and the ingestion.

The app does **not** use LangGraph or LangChain: the request graph is plain Python (`app/rag/pipeline.py`). `request-graph.md` explains why and how it would map onto LangGraph.
