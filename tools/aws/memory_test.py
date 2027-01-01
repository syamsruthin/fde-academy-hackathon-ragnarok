"""Memory checks against a stand-in DynamoDB (moto), so they need no AWS account.

  pip install moto && python tools/aws/memory_test.py
"""
import json, os, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.update(STAGE="staging", LLM_CHAIN="none", MODEL_FIRST="0", TABLE="t", AWS_DEFAULT_REGION="ap-south-1", AWS_ACCESS_KEY_ID="x", AWS_SECRET_ACCESS_KEY="x")
os.environ.pop("OPENROUTER_API_KEY", None)
import boto3
from moto import mock_aws
bad = []


def check(name, ok, got=""):
    print("PASS" if ok else "FAIL", name, "" if ok else str(got)[:400])
    if not ok:
        bad.append(name)


with mock_aws():
    boto3.client("dynamodb").create_table(TableName="t", BillingMode="PAY_PER_REQUEST",
        AttributeDefinitions=[{"AttributeName": a, "AttributeType": "S"} for a in ("pk", "sk")],
        KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}, {"AttributeName": "sk", "KeyType": "RANGE"}])
    from app.cloud import handler as h, memory, store
    from app.rag import db, pipeline
    t = store.table()
    for sub, lid, role in (("a", "CU-11738", "customer"), ("b", "CU-10006", "customer"), ("m", "ST-031", "claims_manager")):
        t.put_item(Item={"pk": f"USER#{sub}", "sk": "PROFILE", "lanesure_id": lid, "role": role, "name": lid})

    def call(method, path, sub, body=None):
        r = h.handler({"version": "2.0", "routeKey": "x", "rawPath": path, "rawQueryString": "", "headers": {"content-type": "application/json", "host": "x"},
                       "requestContext": {"http": {"method": method, "path": path, "sourceIp": "1.1.1.1", "protocol": "HTTP/1.1"}, "stage": "$default",
                                          "authorizer": {"jwt": {"claims": {"sub": sub}}}},
                       "body": json.dumps(body) if body else None, "isBase64Encoded": False}, None)
        return r["statusCode"], json.loads(r["body"])

    def ask(sub, conv, q):
        return call("POST", "/api/ask", sub, {"question": q, "conversation_id": conv})[1]

    mine = db.claims_of("CU-11738")[0]["claim_no"]
    C = "conv-0001"
    ask("a", C, f"What is the status of claim {mine}?")
    check("the function keeps nothing itself", pipeline.MEMORY == {}, pipeline.MEMORY)
    r = ask("a", C, "How much will be paid on it?"); check("a follow-up finds the claim in the table", mine in r["answer"], r["answer"])
    before = memory.load("a", C)
    r = ask("a", C, "What is the status of claim CL-26-0005252?"); check("another person's claim is refused", r["refused"], r)
    check("a refused question changes nothing in working memory", memory.load("a", C)[0] == before[0], memory.load("a", C))
    r = ask("b", C, "How much will be paid on it?"); check("another account with the same conversation id gets no memory", mine not in r["answer"], r["answer"])
    check("another account cannot open the history", all(mine not in json.dumps(x) for x in call("GET", f"/api/conversations/{C}", "b")[1].get("turns", [])))
    s, b = call("GET", "/api/conversations", "a"); check("list and recent claims", len(b["conversations"]) == 1 and b["recent_claims"] == [mine], b)
    s, b = call("GET", f"/api/conversations/{C}", "a"); check("history has the three turns in order", [x["refused"] for x in b["turns"]] == [False, False, True], b)

    r = ask("m", "conv-mgr1", "What is the phone number of the policyholder on claim CL-26-0004577?")
    saved = json.dumps(memory.conversation("m", "conv-mgr1", {"id": "ST-031", "role": "claims_manager"}))
    number = "".join(c for c in r["answer"].split(" is ")[-1] if c.isdigit())[-10:]
    check("a manager sees the phone number, but it is saved masked", len(number) == 10 and number not in "".join(c for c in saved if c.isdigit()) and number[-4:] in saved, (r["answer"], saved))

    t.update_item(Key={"pk": "USER#m", "sk": "PROFILE"}, UpdateExpression="SET #r = :r", ExpressionAttributeNames={"#r": "role"}, ExpressionAttributeValues={":r": "claims_executive"})
    s, b = call("GET", "/api/conversations/conv-mgr1", "m"); check("after a change of role the old answer is hidden", "Hidden" in b["turns"][0]["answer"], b)

    mem, v = memory.load("a", C)
    out = {"answer": "x", "value": None, "sources": [], "refused": False}
    check("two tabs: the first save wins", memory.save("a", C, v, mem, "one", out, "customer") and not memory.save("a", C, v, {"claim": "CL-26-0000000"}, "two", out, "customer"))
    check("two tabs: working memory is the first tab's", memory.load("a", C)[0].get("claim") == mine, memory.load("a", C))

    real = memory._expires; memory._expires = lambda: int(time.time()) - 1
    ask("a", "conv-old1", f"What is the status of claim {mine}?"); memory._expires = real
    check("an expired conversation is not listed, though its row still exists", "conv-old1" not in json.dumps(call("GET", "/api/conversations", "a")[1]) and "Item" in t.get_item(Key={"pk": "USER#a", "sk": "CONV#conv-old1"}))
    check("an expired conversation is not remembered", memory.load("a", "conv-old1")[0] == {})
    s, _ = call("GET", "/api/conversations/conv-old1", "a"); check("an expired conversation cannot be opened", s == 404, s)

    call("DELETE", f"/api/conversations/{C}", "a"); check("delete one", call("GET", f"/api/conversations/{C}", "a")[0] == 404)
    ask("a", "conv-0002", f"What is the status of claim {mine}?"); call("DELETE", "/api/memory", "a")
    check("delete everything keeps the account", call("GET", "/api/conversations", "a")[1] == {"conversations": [], "recent_claims": []} and call("GET", "/api/me", "a")[0] == 200)
    check("one person's delete leaves others alone", len(call("GET", "/api/conversations", "b")[1]["conversations"]) == 1)
    for n in range(51):
        ok = store.take("T", 50)
    check("the 51st use of a limit of 50 is turned away", not ok)
print(f"{len(bad)} failed" if bad else "all passed")
sys.exit(bool(bad))
