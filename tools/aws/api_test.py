"""Checks of the AWS entry point that need no AWS account: who is asking, limits, deadlines and input checks.

  python tools/aws/api_test.py
"""
import json, os, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.update(STAGE="staging", LLM_CHAIN="none", MODEL_FIRST="0")
os.environ.pop("OPENROUTER_API_KEY", None)
from app.cloud import handler as h, memory, store
from app.rag import llm

PEOPLE = {"sub-customer": {"id": "CU-11738", "role": "customer", "name": "Meera"}, "sub-exec": {"id": "ST-003", "role": "claims_executive", "name": "Divya"}}
used = {}
store.profile = lambda sub: PEOPLE.get(sub)


def take(what, limit):
    if used.get(what, 0) >= limit:
        return False
    used[what] = used.get(what, 0) + 1
    return True


store.take = take
memory.load, memory.save = (lambda sub, conv: ({}, 0)), (lambda *a: True)          # memory_test.py covers these
bad = []


def check(name, ok, got=""):
    print("PASS" if ok else "FAIL", name, "" if ok else got)
    if not ok:
        bad.append(name)


def call(method, path, body=None, sub=None):
    event = {"version": "2.0", "routeKey": f"{method} {path}", "rawPath": path, "rawQueryString": "", "headers": {"content-type": "application/json", "host": "x"},
             "requestContext": {"http": {"method": method, "path": path, "sourceIp": "1.1.1.1", "protocol": "HTTP/1.1"}, "stage": "$default"},
             "body": json.dumps(body) if body is not None else None, "isBase64Encoded": False}
    if sub:
        event["requestContext"]["authorizer"] = {"jwt": {"claims": {"sub": sub}}}
    r = h.handler(event, None)
    return r["statusCode"], json.loads(r["body"])


Q = {"question": "What is the status of claim CL-26-0003648?", "conversation_id": "test-00001"}
s, b = call("GET", "/api/health"); check("health needs no sign-in", s == 200 and b["ok"], (s, b))
s, b = call("POST", "/api/ask", Q); check("no token: 401", s == 401, (s, b))
s, b = call("POST", "/api/ask", Q, "sub-unknown"); check("account with no LaneSure id: 403", s == 403, (s, b))
s, b = call("GET", "/api/me", sub="sub-exec"); check("me returns the id from our table", s == 200 and b["id"] == "ST-003", (s, b))
s, b = call("POST", "/api/ask", Q, "sub-customer"); check("another customer's claim is refused", s == 200 and b["refused"], (s, b))
s, b = call("POST", "/api/ask", {**Q, "user": {"id": "ST-031", "role": "claims_manager"}}, "sub-customer")
check("a role sent by the browser is ignored", s == 200 and b["refused"], (s, b))
s, b = call("POST", "/api/ask", Q, "sub-exec"); check("staff get the same claim", s == 200 and not b["refused"] and b["sources"], (s, b))
s, b = call("POST", "/api/ask", {**Q, "question": "x" * 1001}, "sub-exec"); check("a question over 1,000 characters: 422", s == 422, s)
s, b = call("POST", "/api/ask", {**Q, "conversation_id": "a|b"}, "sub-exec"); check("odd conversation id: 422", s == 422, s)
used["QUESTIONS"] = h.QUESTIONS_A_DAY
s, b = call("POST", "/api/ask", Q, "sub-exec"); check("over the daily limit: 429", s == 429 and "tomorrow" in b["detail"], (s, b))
PEOPLE["sub-test"] = {**PEOPLE["sub-exec"], "release_test": True}
s, b = call("POST", "/api/ask", Q, "sub-test"); check("the release test's account has no daily limit on staging", s == 200, (s, b))
h.STAGE = "production"; s, b = call("POST", "/api/ask", Q, "sub-test"); h.STAGE = "staging"; check("and has one in production", s == 429, (s, b))

# Deadline and the limit on written answers
t = llm.DEADLINE.set(time.time() + 2); check("a call gets only the time that is left", 1 < llm.left(12) <= 2); llm.DEADLINE.reset(t)
check("with no deadline a call keeps its own limit", llm.left(12) == 12)
g = llm.WRITE_GATE.set(lambda: False); check("no written answer once the limit is used", llm.complete("s", "never asked before") is None); llm.WRITE_GATE.reset(g)

# The direct door used by the release tests
r = h.handler({"test_ask": {"question": Q["question"], "user": {"id": "ST-003", "role": "claims_executive"}}}, None)
check("staging answers a direct test call", bool(r["answer"]) and not r["refused"], r)
h.STAGE = "production"
try:
    h.handler({"test_ask": {"question": "x", "user": {"id": "ST-003", "role": "claims_executive"}}}, None); check("production has no direct door", False)
except ValueError:
    check("production has no direct door", True)
print(f"{len(bad)} failed" if bad else "all passed")
sys.exit(bool(bad))
