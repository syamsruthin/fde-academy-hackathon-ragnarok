"""The AWS entry point. Lambda calls `handler`; the pipeline behind it is the same one the local app runs.

Who is asking comes only from the sign-in token. API Gateway has already checked the token's signature, expiry and
audience, and passes on its claims. The token's user id (`sub`) is looked up in our own table to get the LaneSure id and
role. An id or role in the request body is ignored."""
from __future__ import annotations
import json, os, sys, time, traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import openai  # noqa: F401  loaded while Lambda starts, because the pipeline imports it only at the first model call
from fastapi import FastAPI, HTTPException, Request
from mangum import Mangum
from pydantic import BaseModel, Field

from app.cloud import store
from app.rag import graph, llm, pipeline, retrieve, rules
from app.rag.corpus import chunks

STAGE = os.environ.get("STAGE", "local")
RELEASE = os.environ.get("RELEASE", "local")
QUESTIONS_A_DAY = int(os.environ.get("QUESTIONS_A_DAY", 50))
WRITTEN_A_DAY = int(os.environ.get("WRITTEN_A_DAY", 20))
SECONDS = 24                # API Gateway gives up at 30; leave room for a cold start and the database

# Done once per instance while Lambda starts it, so the first question does not pay for it
chunks(); retrieve.index(); rules.wordings(); graph.edges()

_key = {"tried": 0.0}


def load_key() -> None:
    """Read the model key from Parameter Store, once per instance. If it is missing the app still answers what code can
    answer, and looks again after a minute."""
    if os.environ.get("OPENROUTER_API_KEY") or not os.environ.get("KEY_PARAMETER") or time.time() - _key["tried"] < 60:
        return
    _key["tried"] = time.time()
    try:
        import boto3
        value = boto3.client("ssm").get_parameter(Name=os.environ["KEY_PARAMETER"], WithDecryption=True)["Parameter"]["Value"].strip()
        if value:
            os.environ["OPENROUTER_API_KEY"] = value
    except Exception as e:
        print(json.dumps({"event": "key_missing", "error": type(e).__name__}), flush=True)


def log(t0: float, out: dict, path: dict, role: str, **more) -> None:
    """One line per question. Never the question, the answer or an id: only what monitoring needs."""
    print(json.dumps({"event": "ask", "ms": round((time.time() - t0) * 1000), "role": role, "refused": bool(out.get("refused")),
                      "not_found": out.get("value") == "not_found", "route": path.get("route"), "read_by": path.get("read_by"),
                      "written_by": path.get("written_by"), "release": RELEASE[:7],
                      "steps": {s["name"]: s["ms"] for s in path.get("steps", [])}, **more}), flush=True)


def answer(question: str, user: dict, conversation_id: str | None, limited: bool = True) -> dict:
    t0 = time.time()
    load_key()
    over = {"written": False}

    def gate() -> bool:
        ok = store.take("WRITTEN", WRITTEN_A_DAY)
        over["written"] = over["written"] or not ok
        return ok

    tokens = [(llm.DEADLINE, llm.DEADLINE.set(t0 + SECONDS)), (llm.WRITE_GATE, llm.WRITE_GATE.set(gate if limited else None))]
    try:
        out = pipeline.ask(question, user, conversation_id, with_trace=True)
        path = out["trace"]
        if over["written"]:
            out = {"answer": "Today's limit for written answers is used up, so I can't explain this rule until tomorrow. "
                             "Claim status, payable amounts and approval questions still work.",
                   "value": None, "sources": [], "refused": False, "trace": path}
        log(t0, out, path, user["role"], over_limit=over["written"])
        return out
    except Exception as e:
        traceback.print_exc()
        log(t0, {}, {}, user["role"], error=type(e).__name__)
        return {"answer": "Sorry, I couldn't work that out. Please rephrase or give the claim number.", "value": None,
                "sources": [], "refused": False, "trace": None, "failed": True}
    finally:
        for var, token in tokens:
            var.reset(token)


api = FastAPI(title="LaneSure claims desk assistant", docs_url=None, redoc_url=None, openapi_url=None)


def signed_in(request: Request) -> dict:
    event = request.scope.get("aws.event") or {}
    sub = (((event.get("requestContext") or {}).get("authorizer") or {}).get("jwt") or {}).get("claims", {}).get("sub")
    if not sub:
        raise HTTPException(401, "Please sign in.")
    who = store.profile(sub)
    if not who:
        raise HTTPException(403, "This account is not linked to a LaneSure id yet.")
    return who


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    conversation_id: str = Field(pattern=r"^[A-Za-z0-9-]{8,64}$")


@api.get("/api/health")
def health():
    return {"ok": True, "stage": STAGE, "release": RELEASE[:7], "chunks": len(chunks())}


@api.get("/api/me")
def me(request: Request):
    return signed_in(request)


@api.post("/api/ask")
def ask(body: Question, request: Request):
    who = signed_in(request)
    if not store.take("QUESTIONS", QUESTIONS_A_DAY):
        raise HTTPException(429, f"Today's limit of {QUESTIONS_A_DAY} questions is used up. Please come back tomorrow.")
    return answer(body.question, {"id": who["id"], "role": who["role"]}, body.conversation_id)


_http = Mangum(api, lifespan="off")


def handler(event, context):
    """Web requests come from API Gateway. On staging only, the release tests call the function directly with an AWS
    identity to ask as many different people. Production has no such door."""
    if "requestContext" in event:
        return _http(event, context)
    if STAGE == "staging" and "test_ask" in event:
        t = event["test_ask"]
        return answer(t["question"], t["user"], t.get("conversation_id"), limited=False)
    raise ValueError("unknown event")
