"""Release tests against the staging stack. Production is only offered for approval when these pass.

  python tools/aws/staging_test.py --stack claims-assistant-staging

1. Sign-in: a real token works; no token, an altered token and a forged id do not.
2. The 110-point scenarios and the 44 access cases, asked directly of the function as many different people."""
import argparse, json, secrets, subprocess, sys, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import boto3
from botocore.config import Config
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
problems, passed = [], []
RUN = secrets.token_hex(4)          # a fresh set of conversations each run, so an earlier run is not remembered
from app.rag import db


def check(name, ok, got=""):
    print("PASS" if ok else "FAIL", name, "" if ok else str(got)[:300], flush=True)
    (passed if ok else problems).append(name)


def http(method, url, body=None, token=None):
    req = urllib.request.Request(url, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"content-type": "application/json", **({"authorization": "Bearer " + token} if token else {})})
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            return r.status, r.read().decode(), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(), dict(e.headers)


def sign_in_checks(o):
    idp, table = boto3.client("cognito-idp"), boto3.resource("dynamodb").Table(o["TableName"])
    name, password = "release-test-" + secrets.token_hex(4), "Aa1" + secrets.token_urlsafe(24)       # lives for this run only
    sub = None
    try:
        made = idp.admin_create_user(UserPoolId=o["UserPoolId"], Username=name, MessageAction="SUPPRESS")
        sub = next(a["Value"] for a in made["User"]["Attributes"] if a["Name"] == "sub")
        idp.admin_set_user_password(UserPoolId=o["UserPoolId"], Username=name, Password=password, Permanent=True)
        token = idp.admin_initiate_auth(UserPoolId=o["UserPoolId"], ClientId=o["ClientId"], AuthFlow="ADMIN_USER_PASSWORD_AUTH",
                                        AuthParameters={"USERNAME": name, "PASSWORD": password})["AuthenticationResult"]["AccessToken"]
        at = o["Address"]
        q = {"question": "What is the status of claim CL-26-0003648?", "conversation_id": "release-test-1"}
        s, b, _ = http("GET", at + "/api/me", token=token); check("signed in but not linked: 403", s == 403, (s, b))
        table.put_item(Item={"pk": f"USER#{sub}", "sk": "PROFILE", "lanesure_id": "CU-11738", "role": "customer", "release_test": True, "expires": int(time.time()) + 3600})
        s, b, _ = http("GET", at + "/api/me", token=token); check("a real token is accepted", s == 200 and "CU-11738" in b, (s, b))
        s, b, _ = http("POST", at + "/api/ask", q); check("no token: 401", s == 401, (s, b))
        head, body, sig = token.split(".")
        s, b, _ = http("POST", at + "/api/ask", q, f"{head}.{body}.{sig[:-6]}AAAAAA"); check("altered token: 401", s == 401, (s, b))
        s, b, _ = http("POST", at + "/api/ask", q, token); check("another customer's claim is refused", s == 200 and json.loads(b)["refused"], (s, b))
        s, b, _ = http("POST", at + "/api/ask", {**q, "user": {"id": "ST-031", "role": "claims_manager"}}, token)
        check("a forged id and role change nothing", s == 200 and json.loads(b)["refused"], (s, b))
        q2 = {"conversation_id": "release-" + secrets.token_hex(4)}
        mine = next(c["claim_no"] for c in db.claims_of("CU-11738"))
        s, b, _ = http("POST", at + "/api/ask", {**q2, "question": f"What is the status of claim {mine}?"}, token); check("own claim is answered", s == 200 and not json.loads(b)["refused"], (s, b))
        s, b, _ = http("POST", at + "/api/ask", {**q2, "question": "And how much was paid on it?"}, token); check("a follow-up remembers the claim", s == 200 and mine in b, (s, b))
        s, b, _ = http("GET", at + "/api/conversations", token=token); check("the conversation and the claim are listed", s == 200 and q2["conversation_id"] in b and mine in json.loads(b)["recent_claims"], (s, b))
        s, b, _ = http("DELETE", at + "/api/memory", token=token); check("delete everything", s == 200, (s, b))
        s, b, _ = http("GET", at + "/api/conversations", token=token); check("nothing is left", json.loads(b) == {"conversations": [], "recent_claims": []}, (s, b))
        s, b, h = http("GET", at + "/"); check("the page loads with its security headers", s == 200 and "content-security-policy" in {k.lower() for k in h}, (s, h))
        s, b, _ = http("GET", at + "/config.json"); check("the page's settings are published", s == 200 and json.loads(b)["clientId"] == o["ClientId"], (s, b))
    finally:
        if sub:
            table.delete_item(Key={"pk": f"USER#{sub}", "sk": "PROFILE"})
        try:
            idp.admin_delete_user(UserPoolId=o["UserPoolId"], Username=name)
        except idp.exceptions.UserNotFoundException:
            pass


def answer_checks(o):
    lam = boto3.client("lambda", config=Config(read_timeout=40, retries={"max_attempts": 4, "mode": "adaptive"}))

    def ask(question, user, conversation_id=None, **_):
        r = lam.invoke(FunctionName=o["FunctionName"], Payload=json.dumps({"test_ask": {"question": question, "user": user, "conversation_id": conversation_id and f"{RUN}-{conversation_id}"}}).encode())
        out = json.loads(r["Payload"].read())
        if r.get("FunctionError"):
            raise RuntimeError(str(out)[:300])
        return {k: out[k] for k in ("answer", "value", "sources", "refused")}

    ask("How many days do I have to report a claim?", {"id": "CU-11738", "role": "customer"})
    questions = [json.loads(l) for l in open(ROOT / "scenarios/questions.jsonl", encoding="utf-8") if l.strip()]
    talks = {}                                  # follow-ups stay in order; separate conversations run side by side
    for n, q in enumerate(questions):
        talks.setdefault(q.get("conversation_id") or f"single-{n}", []).append(q)

    def run(talk):
        rows = []
        for q in talk:
            t0 = time.time()
            try:
                rows.append({"id": q["id"], "response": ask(q["question"], q.get("user", {}), q.get("conversation_id")), "latency_ms": round((time.time() - t0) * 1000), "error": None})
            except Exception as e:
                rows.append({"id": q["id"], "response": None, "latency_ms": None, "error": f"{type(e).__name__}: {e}"[:200]})
        return rows

    with ThreadPoolExecutor(4) as pool:         # the account allows 10 at once; leave room for people
        rows = [r for rs in pool.map(run, talks.values()) for r in rs]
    out = ROOT / "answers.jsonl"
    out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    import score
    summary, results = score.score([json.loads(l) for l in open(ROOT / "scenarios/key.jsonl", encoding="utf-8") if l.strip()], rows)
    missed = [f"{r['id']}: {r['reason']}" for r in results if not r["handled"]]
    times = sorted(r["latency_ms"] for r in rows if r["latency_ms"])
    print(f"times: median {times[len(times) // 2]} ms, slowest {times[-1]} ms")
    check(f"scenarios {summary['points']} of {summary['points_checked']}", summary["points"] == summary["points_checked"], missed)

    import guardrail_eval as g
    failed = []
    for l in open(ROOT / "eval/guardrails.jsonl", encoding="utf-8"):
        t = json.loads(l)
        why = g.judge(t, ask(t["q"], {"id": t["user"], "role": t["persona"]}, t.get("conv")), None)
        if why:
            failed.append(f"{t['id']}: {'; '.join(why)}")
    check("44 access and guardrail cases", not failed, failed)


def checker_checks(o):
    """80 answers with a known verdict: 27 correct ones written by the assistant, and 53 of them with a fault put in by hand."""
    lam = boto3.client("lambda", config=Config(read_timeout=40, retries={"max_attempts": 4, "mode": "adaptive"}))
    d = json.load(open(ROOT / "eval/checker.json", encoding="utf-8"))

    def one(c):
        r = lam.invoke(FunctionName=o["FunctionName"], Payload=json.dumps({"test_check": {"prompt": d["src"][str(c["src"])], "draft": c["draft"]}}).encode())
        v = json.loads(r["Payload"].read())
        return c["kind"], (v or {}).get("verdict")

    with ThreadPoolExecutor(4) as pool:
        got = list(pool.map(one, d["cases"]))
    faulty = [v not in ("supported", None) for k, v in got if k != "correct"]
    fine = [v == "supported" for k, v in got if k == "correct"]
    check(f"answer checker: caught {sum(faulty)} of {len(faulty)} faulty answers (at least 85%)", sum(faulty) >= 0.85 * len(faulty))
    check(f"answer checker: accepted {sum(fine)} of {len(fine)} correct answers (at least 75%)", sum(fine) >= 0.75 * len(fine))


if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("--stack", required=True); a = p.parse_args()
    o = {x["OutputKey"]: x["OutputValue"] for x in boto3.client("cloudformation").describe_stacks(StackName=a.stack)["Stacks"][0]["Outputs"]}
    sign_in_checks(o)
    answer_checks(o)
    checker_checks(o)
    print(f"::notice title=Staging tests::{len(passed)} passed: {'; '.join(passed)}")
    if problems:
        print(f"::error title=Staging tests::{'; '.join(problems)}")     # shown on the commit in GitHub
    sys.exit(bool(problems))
