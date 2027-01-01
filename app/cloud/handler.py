"""The AWS entry point. Lambda calls `handler`; the pipeline behind it is the same one the local app runs.

Who is asking comes only from the sign-in token. API Gateway has already checked the token's signature, expiry and
audience, and passes on its claims. The token's user id (`sub`) is looked up in our own table to get the LaneSure id and
role. An id or role in the request body is ignored."""
from __future__ import annotations
import json, os, sys, time, traceback
from pathlib import Path
from typing import Annotated

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import openai  # noqa: F401  loaded while Lambda starts, because the pipeline imports it only at the first model call
from fastapi import FastAPI, HTTPException, Path as PathParam, Request
from mangum import Mangum
from pydantic import BaseModel, Field

from app.cloud import memory, store
from app.rag import checker, graph, llm, pipeline, retrieve, rules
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
                      "written_by": path.get("written_by"), "checked": path.get("checked"), "release": RELEASE[:7],
                      "steps": {s["name"]: s["ms"] for s in path.get("steps", [])}, **more}), flush=True)


def answer(question: str, user: dict, conversation_id: str | None, sub: str, limited: bool = True) -> dict:
    """Load what this conversation remembers, run the pipeline, save what it learned. The function itself keeps nothing,
    so it does not matter which instance gets the next question."""
    t0 = time.time()
    load_key()
    over = {"written": False}

    def gate() -> bool:
        ok = store.take("WRITTEN", WRITTEN_A_DAY)
        over["written"] = over["written"] or not ok
        return ok

    tokens = [(llm.DEADLINE, llm.DEADLINE.set(t0 + SECONDS)), (llm.WRITE_GATE, llm.WRITE_GATE.set(gate if limited else None))]
    key, version, remembered = f"{user['id']}|{conversation_id}", 0, False
    try:
        if conversation_id:
            try:
                pipeline.MEMORY[key], version = memory.load(sub, conversation_id)
                remembered = True
            except Exception as e:                  # without memory a question can still be answered on its own
                print(json.dumps({"event": "memory_failed", "step": "load", "error": type(e).__name__}), flush=True)
                pipeline.MEMORY[key] = {}
        out = pipeline.ask(question, user, conversation_id, with_trace=True)
        path = out["trace"]
        if over["written"] and path.get("written_by") != "model":
            out = {"answer": "Today's limit for written answers is used up, so I can't explain this rule until tomorrow. "
                             "Claim status, payable amounts and approval questions still work.",
                   "value": None, "sources": [], "refused": False, "trace": path}
        if remembered:
            try:
                if not memory.save(sub, conversation_id, version, pipeline.MEMORY.get(key, {}), question, out, user["role"]):
                    print(json.dumps({"event": "memory_conflict"}), flush=True)
            except Exception as e:
                print(json.dumps({"event": "memory_failed", "step": "save", "error": type(e).__name__}), flush=True)
        log(t0, out, path, user["role"], over_limit=over["written"])
        return out
    except Exception as e:
        traceback.print_exc()
        log(t0, {}, {}, user["role"], error=type(e).__name__)
        return {"answer": "Sorry, I couldn't work that out. Please rephrase or give the claim number.", "value": None,
                "sources": [], "refused": False, "trace": None, "failed": True}
    finally:
        pipeline.MEMORY.pop(key, None)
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
    return {**who, "sub": sub}


CONVERSATION = r"^[A-Za-z0-9-]{8,64}$"


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    conversation_id: str = Field(pattern=CONVERSATION)


@api.get("/api/health")
def health():
    return {"ok": True, "stage": STAGE, "release": RELEASE[:7], "chunks": len(chunks())}


@api.get("/api/me")
def me(request: Request):
    return {k: v for k, v in signed_in(request).items() if k not in ("sub", "release_test")}


@api.get("/api/conversations")
def conversations(request: Request):
    return memory.conversations(signed_in(request)["sub"])


Conversation = Annotated[str, PathParam(pattern=CONVERSATION)]


@api.get("/api/conversations/{conv}")
def conversation(conv: Conversation, request: Request):
    who = signed_in(request)
    turns = memory.conversation(who["sub"], conv, who)
    if not turns:
        raise HTTPException(404, "That conversation is no longer saved.")
    return {"id": conv, "turns": turns}


@api.delete("/api/conversations/{conv}")
def forget(conv: Conversation, request: Request):
    memory.forget(signed_in(request)["sub"], conv)
    return {"deleted": True}


@api.delete("/api/memory")
def forget_all(request: Request):
    memory.forget_all(signed_in(request)["sub"])
    return {"deleted": True}


@api.post("/api/ask")
def ask(body: Question, request: Request):
    who = signed_in(request)
    limited = not (STAGE == "staging" and who.get("release_test"))      # the release tests must not use up the allowance of people
    if limited and not store.take("QUESTIONS", QUESTIONS_A_DAY):
        raise HTTPException(429, f"Today's limit of {QUESTIONS_A_DAY} questions is used up. Please come back tomorrow.")
    return answer(body.question, {"id": who["id"], "role": who["role"]}, body.conversation_id, who["sub"], limited)


_http = Mangum(api, lifespan="off")


def handler(event, context):
    """Web requests come from API Gateway. On staging only, the release tests call the function directly with an AWS
    identity to ask as many different people. Production has no such door."""
    if "requestContext" in event:
        return _http(event, context)
    if STAGE == "staging" and "test_ask" in event:
        t = event["test_ask"]
        return answer(t["question"], t["user"], t.get("conversation_id"), "test-" + t["user"]["id"], limited=False)
    if STAGE == "staging" and "test_check" in event:
        return checker.check(event["test_check"]["prompt"], event["test_check"]["draft"])
    raise ValueError("unknown event")
