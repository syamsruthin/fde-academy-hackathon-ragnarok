"""LLM access through OpenRouter (or any OpenAI-compatible chain), with a response cache keyed by prompt hash.
The LLM only routes and phrases. It never computes amounts, decides access or chooses the value."""
from __future__ import annotations
import hashlib, json, os, time
from contextvars import ContextVar
from pathlib import Path

CACHE = Path(os.environ.get("LLM_CACHE", Path(__file__).resolve().parents[2] / "corpus" / "llm_cache.jsonl"))
_mem: dict[str, str] = {}
_MANDATORY_REASONING: set[str] = set()

# Set by the AWS handler for each request (docs/aws); unset everywhere else, where nothing changes.
DEADLINE: ContextVar[float | None] = ContextVar("deadline", default=None)     # when this request must be answered by
WRITE_GATE: ContextVar = ContextVar("write_gate", default=None)               # asked before each paid written answer


def left(most: float) -> float:
    """Seconds a call may take: its own limit, or what remains of the request's time if that is less."""
    d = DEADLINE.get()
    return most if d is None else min(most, d - time.time())

# Paid models allowed (organisers confirmed, D-036). Sonnet 5.5 was best on the LLM-path questions (110/110, reworded
# 33/33, ~2 s, about $0.007 a call); Haiku 5.5 is the cheap fast backup; the free Nvidia models stay as the last resort.
DEFAULT_CHAIN = ("https://openrouter.ai/api/v1|anthropic/claude-sonnet-5.5|OPENROUTER_API_KEY,"
                 "https://openrouter.ai/api/v1|anthropic/claude-haiku-5.5|OPENROUTER_API_KEY,"
                 "https://openrouter.ai/api/v1|nvidia/nemotron-3-ultra-550b-a55b:free|OPENROUTER_API_KEY,"
                 "https://openrouter.ai/api/v1|nvidia/nemotron-3.5-super-vl:free|OPENROUTER_API_KEY,"
                 "https://openrouter.ai/api/v1|google/gemma-4-31b-it:free|OPENROUTER_API_KEY,"
                 "https://openrouter.ai/api/v1|z-ai/glm-5.3:free|OPENROUTER_API_KEY")


def _load():
    if _mem or not CACHE.exists():
        return
    for l in open(CACHE, encoding="utf-8"):
        try:
            r = json.loads(l); _mem[r["k"]] = r["v"]
        except Exception:
            pass


def chain(spec: str | None = None) -> list[tuple[str, str, str]]:
    raw = spec or os.environ.get("LLM_CHAIN") or DEFAULT_CHAIN
    return [tuple(m.split("|")) for m in raw.split(",") if m.count("|") == 2]


def available() -> bool:
    return any(k == "NONE" or os.environ.get(k) for _, _, k in chain())


_bedrock = None


def bedrock(model: str, system: str, user: str, max_tokens: int) -> str:
    """One call to a model on Amazon Bedrock. Access comes from the function's role, so there is no key."""
    global _bedrock
    if _bedrock is None:
        import boto3
        from botocore.config import Config
        _bedrock = boto3.client("bedrock-runtime", config=Config(connect_timeout=2, read_timeout=6, retries={"total_max_attempts": 1}))
    r = _bedrock.converse(modelId=model, system=[{"text": system}], messages=[{"role": "user", "content": [{"text": user}]}],
                          inferenceConfig={"maxTokens": max_tokens, "temperature": 0})
    return "".join(p.get("text", "") for p in r["output"]["message"]["content"]).strip()


def complete(system: str, user: str, max_tokens=500, timeout=12, json_mode=False, chain_spec=None, budget=20) -> str | None:
    _load()
    key = hashlib.sha256(json.dumps([system, user, json_mode]).encode()).hexdigest()
    if key in _mem:
        return _mem[key]
    gate = WRITE_GATE.get()
    if chain_spec is None and gate and not gate():     # only the answer writer runs on the default chain
        return None
    from openai import OpenAI
    t0 = time.time()
    for base, model, key_env in chain(chain_spec):
        api_key = os.environ.get(key_env, "") if key_env != "NONE" else "none"
        if not api_key or time.time() - t0 > budget or left(timeout) < 1:
            continue
        try:
            if base == "bedrock":
                out = bedrock(model, system, user, max_tokens)
                if out:
                    _mem[key] = out
                    return out
                continue
            client = OpenAI(base_url=base, api_key=api_key, timeout=left(timeout), max_retries=0)  # fail fast, next model
            kw = {"response_format": {"type": "json_object"}} if json_mode else {}
            # Free Nvidia models are reasoning models: with reasoning on they spend the whole token budget thinking and
            # return empty text after ~14 s. Off, they answer in ~1.3 s (smoke test 19 Dec).
            # Some models (Sonnet 5.5, Gemini 3.8 Flash) refuse to turn reasoning off: use "low" effort for them, with
            # room in the token budget for the thinking.
            msgs = [{"role": "system", "content": system}, {"role": "user", "content": user}]
            if model in _MANDATORY_REASONING:
                kw["extra_body"] = {"reasoning": {"effort": "low"}}
                r = client.chat.completions.create(model=model, temperature=0, max_tokens=max_tokens + 2000, messages=msgs, **kw)
            else:
                kw["extra_body"] = {"reasoning": {"enabled": False}}
                try:
                    r = client.chat.completions.create(model=model, temperature=0, max_tokens=max_tokens, messages=msgs, **kw)
                except Exception as e:
                    if "reasoning is mandatory" not in str(e).lower():
                        raise
                    _MANDATORY_REASONING.add(model)
                    kw["extra_body"] = {"reasoning": {"effort": "low"}}
                    r = client.chat.completions.create(model=model, temperature=0, max_tokens=max_tokens + 2000, messages=msgs, **kw)
            out = (r.choices[0].message.content or "").strip()
            if out:
                _mem[key] = out
                try:
                    with open(CACHE, "a", encoding="utf-8") as f:
                        f.write(json.dumps({"k": key, "v": out}, ensure_ascii=False) + "\n")
                except OSError:
                    pass
                return out
            print(f"LLM {model} returned no text ({r.choices[0].finish_reason})")
        except Exception as e:
            print(json.dumps({"event": "model_failed", "model": model, "error": type(e).__name__}), flush=True)
            print(f"LLM {model} failed after {time.time()-t0:.1f}s: {type(e).__name__} {str(e)[:120]}")
    return None
