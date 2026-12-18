"""LaneSure claims desk assistant: POST /ask (contract in hackathon/API.md).

Pipeline: guard -> identity and scope -> router -> one tool (database, payout calculator, rule lookup, claim
evidence, or filtered hybrid retrieval + LLM) -> answer -> scrub. See docs/ and DecisionLog.md.

Run:   pip install -r app/requirements.txt && python app/app.py      (serves http://127.0.0.1:8000/ask)
"""
import os, sys, time, traceback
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
    from app.rag import retrieve, rules
    retrieve.index(); rules.wordings()
    print(f"ready in {time.time() - t:.1f}s")


@app.post("/ask")
def ask(req: Ask):
    try:
        return pipeline.ask(req.question, req.user.model_dump(), req.conversation_id)
    except Exception:
        traceback.print_exc()
        return {"answer": "Sorry, I couldn't work that out. Please rephrase or give the claim number.", "value": None,
                "sources": [], "refused": False}


@app.get("/", response_class=HTMLResponse)
def chat():
    """Chat page: persona picker, conversation memory, sources and guardrail demos; optional voice in and out."""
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
