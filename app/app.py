"""LaneSure claims desk assistant: POST /ask (contract in hackathon/API.md).

Pipeline: guard -> identity and scope -> router -> one tool (database, payout calculator, rule lookup, claim
evidence, or filtered hybrid retrieval + LLM) -> answer -> scrub. See docs/ and DecisionLog.md.

Run:   pip install -r app/requirements.txt && python app/app.py      (serves http://127.0.0.1:8000/ask)
"""
import json, os, sys, time, traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

_ENV = ROOT / "app" / ".env"
if _ENV.exists():
    for _line in open(_ENV, encoding="utf-8-sig"):
        _k, _eq, _v = _line.strip().partition("=")
        if _eq and not _k.startswith("#") and _v.strip():
            os.environ.setdefault(_k.strip(), _v.strip())

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from app.rag import pipeline
from app.rag.corpus import chunks

app = FastAPI(title="LaneSure claims desk assistant")


class User(BaseModel):
    id: str
    role: str


class Ask(BaseModel):
    question: str
    user: User
    conversation_id: str | None = None


@app.on_event("startup")
def warm():
    t = time.time()
    chunks()
    from app.rag import graph, retrieve, rules
    retrieve.index(); rules.wordings(); graph.edges()
    print(f"ready in {time.time() - t:.1f}s")


def _log(t0, role, out, error=None, path=None):
    """One JSON line per request (D-059). No question text, ids or answer text: only what monitoring needs."""
    try:
        v = out.get("value") if out else None
        print(json.dumps({"event": "ask", "ms": round((time.time() - t0) * 1000), "role": role,
                          "refused": bool(out and out.get("refused")), "not_found": v == "not_found",
                          "has_value": v not in (None, "not_found"), "sources": len((out or {}).get("sources") or []),
                          "route": (path or {}).get("route"), "read_by": (path or {}).get("read_by"),
                          "steps": {s["name"]: s["ms"] for s in (path or {}).get("steps", [])}, "error": error}), flush=True)
    except Exception:
        pass


@app.post("/ask")
def ask(req: Ask, trace: bool = False):
    """The contract in hackathon/API.md. /ask?trace=1 adds a "trace" field with the path of the answer (D-064)."""
    t0 = time.time()
    try:
        out = pipeline.ask(req.question, req.user.model_dump(), req.conversation_id, with_trace=True)
        path = out.pop("trace")
        _log(t0, req.user.role, out, path=path)
        return {**out, "trace": path} if trace else out
    except Exception as e:
        traceback.print_exc()
        out = {"answer": "Sorry, I couldn't work that out. Please rephrase or give the claim number.", "value": None,
               "sources": [], "refused": False}
        _log(t0, req.user.role, out, type(e).__name__)
        return out


class SignIn(BaseModel):
    id: str
    role: str


ROLE_NAMES = {"customer": "customer", "claims_executive": "claims executive", "claims_manager": "claims manager",
              "head_of_claims": "head of claims", "surveyor": "surveyor"}


@app.post("/signin")
def signin(req: SignIn):
    """Check an id against the database for the chat page's sign-in step. Demo only: there is no password.
    Customers get no name back, so the endpoint can't be used to look people up. /ask enforces access again."""
    from app.rag import db
    uid, role = req.id.strip().upper(), req.role
    if role == "customer":
        if db.customer(uid):
            return {"ok": True, "id": uid, "role": "customer", "display": f"Customer {uid}"}
        if db.staff(uid):
            return {"ok": False, "error": f"{uid} is a staff id. Choose a staff role to sign in with it."}
        return {"ok": False, "error": f"There's no customer with the id {uid}. Customer ids look like CU-10006."}
    if role in ("claims_executive", "claims_manager"):
        s = db.staff(uid)
        if not s:
            if db.customer(uid):
                return {"ok": False, "error": f"{uid} is a customer id. Choose Customer to sign in with it."}
            return {"ok": False, "error": f"There's no staff member with the id {uid}. Staff ids look like ST-003."}
        have = s["role"]
        allowed = {"claims_executive": ("claims_executive", "claims_manager", "head_of_claims"),
                   "claims_manager": ("claims_manager", "head_of_claims")}[role]
        if have not in allowed:
            return {"ok": False, "error": f"{uid} is a {ROLE_NAMES.get(have, have)} in the staff records, "
                                         f"so they can't sign in as a {ROLE_NAMES[role]}."}
        return {"ok": True, "id": uid, "role": role,
                "display": f"{s['full_name']} · {ROLE_NAMES[role]}" + (f" (staff record: {ROLE_NAMES.get(have, have)})" if have != role else "")}
    return {"ok": False, "error": "Choose a role first."}


@app.get("/", response_class=HTMLResponse)
def chat():
    """Chat page: sign-in step (role + id), conversation memory, sources and guardrail demos; optional voice in and out."""
    return (ROOT / "app" / "static" / "chat.html").read_text(encoding="utf-8")


@app.get("/voice", response_class=HTMLResponse)
def voice():
    """Voice page for scenario D9: browser speech-to-text in, /ask, browser text-to-speech out, sources on screen."""
    return (ROOT / "app" / "static" / "voice.html").read_text(encoding="utf-8")


@app.get("/health")
def health():
    return {"ok": True, "chunks": len(chunks())}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))
