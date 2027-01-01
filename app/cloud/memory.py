"""What the assistant remembers, in three layers (docs/aws/PLAN.md, Memory).

  working memory   claim, policy, garage and last question of one conversation. The only layer the model ever sees.
  history          the questions and answers, for the person to read again. Never sent to a model.
  recent claims    the last five claim numbers a person asked about, for the start page.

None of them holds facts about a claim: those are read fresh from the claims database for every question. Contact
details are masked before anything is saved. Rows expire after 30 days; DynamoDB can take days to remove an expired row,
so every read here also skips them."""
from __future__ import annotations
import time
from decimal import Decimal

from app.rag import db, pipeline, scrub
from . import store

DAYS = 30
KEEP_RECENT = 5


def _expires() -> int:
    return int(time.time()) + DAYS * 86400


def _query(pk: str, begins: str, **kw) -> list[dict]:
    from boto3.dynamodb.conditions import Key
    rows, start = [], {}
    while True:
        r = store.table().query(KeyConditionExpression=Key("pk").eq(pk) & Key("sk").begins_with(begins), ConsistentRead=True, **kw, **start)
        rows += r["Items"]
        if not r.get("LastEvaluatedKey"):
            break
        start = {"ExclusiveStartKey": r["LastEvaluatedKey"]}
    return [r for r in rows if int(r.get("expires", 0)) > time.time()]


def _plain(x):
    """DynamoDB returns numbers as Decimal, which JSON cannot write."""
    if isinstance(x, Decimal):
        return int(x) if x == x.to_integral_value() else float(x)
    if isinstance(x, dict):
        return {k: _plain(v) for k, v in x.items()}
    return [_plain(v) for v in x] if isinstance(x, list) else x


def _mask(s):
    """Masked as for a customer, whoever asked: saved text gets the strictest view."""
    return scrub._mask(s, "customer") if isinstance(s, str) else s


def load(sub: str, conv: str) -> tuple[dict, int]:
    """(working memory, its version). The key starts with the signed-in account, so another person's conversation id finds nothing."""
    row = store.table().get_item(Key={"pk": f"USER#{sub}", "sk": f"CONV#{conv}"}, ConsistentRead=True).get("Item")
    if not row or int(row["expires"]) <= time.time():
        return {}, int(row["version"]) if row else 0
    return _plain(row.get("memory") or {}), int(row["version"])


def save(sub: str, conv: str, version: int, mem: dict, question: str, out: dict, role: str) -> bool:
    """Save one turn. False when another tab saved this conversation first: its working memory then stays, and only the
    history gets this turn."""
    from botocore.exceptions import ClientError
    t, now, until = store.table(), int(time.time() * 1000), _expires()
    asked = _mask(question)
    t.put_item(Item={"pk": f"CONV#{sub}#{conv}", "sk": f"TURN#{now:013d}", "question": asked, "answer": _mask(out["answer"]),
                     "value": None if out["value"] is None else str(_mask(out["value"])), "sources": [_mask(s) for s in out["sources"]],
                     "refused": bool(out["refused"]), "role": role, "expires": until})
    if mem.get("claim") and not out["refused"]:
        t.put_item(Item={"pk": f"USER#{sub}", "sk": f"RECENT#{mem['claim']}", "asked": now, "expires": until})
    keep = {k: _mask(v) for k, v in mem.items()}
    try:
        t.update_item(Key={"pk": f"USER#{sub}", "sk": f"CONV#{conv}"},
                      UpdateExpression="SET memory = :m, version = :next, updated = :now, expires = :exp, title = if_not_exists(title, :title)",
                      ConditionExpression="attribute_not_exists(version) OR version = :seen",
                      ExpressionAttributeValues={":m": keep, ":next": version + 1, ":seen": version, ":now": now, ":exp": until, ":title": asked[:60]})
        return True
    except ClientError as e:
        if e.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return False
        raise


def conversations(sub: str) -> dict:
    pk = f"USER#{sub}"
    convs = sorted(_query(pk, "CONV#"), key=lambda r: -r["updated"])
    recent = sorted(_query(pk, "RECENT#"), key=lambda r: -r["asked"])[:KEEP_RECENT]
    return {"conversations": [{"id": r["sk"][5:], "title": r["title"], "updated": int(r["updated"])} for r in convs],
            "recent_claims": [r["sk"][7:] for r in recent]}


def _still_allowed(turn: dict, who: dict) -> bool:
    """Access is checked again when a saved answer is reopened: a role can change and an authorisation can be withdrawn."""
    if turn["role"] != who["role"]:
        return False
    user = {"id": who["id"], "role": who["role"]}
    text = " ".join([turn["question"], turn["answer"]])
    return all(pipeline.scope_claim(c.upper(), user, who["role"])[0] for c in set(pipeline.CLAIM.findall(text)) if db.claim(c.upper()))


def conversation(sub: str, conv: str, who: dict) -> list[dict]:
    turns = []
    for r in _query(f"CONV#{sub}#{conv}", "TURN#"):
        r = _plain(r)
        if not r["refused"] and not _still_allowed(r, who):
            r.update(answer="Hidden, because your access has changed since this was answered.", value=None, sources=[])
        turns.append({k: r.get(k) for k in ("question", "answer", "value", "sources", "refused")})
    return turns


def _delete(rows: list[dict]) -> None:
    with store.table().batch_writer() as batch:
        for r in rows:
            batch.delete_item(Key={"pk": r["pk"], "sk": r["sk"]})


def forget(sub: str, conv: str) -> None:
    _delete(_query(f"CONV#{sub}#{conv}", "TURN#"))
    _delete([{"pk": f"USER#{sub}", "sk": f"CONV#{conv}"}])


def forget_all(sub: str) -> None:
    """Everything except the link to the LaneSure id, which is the account itself and not a memory."""
    for r in _query(f"USER#{sub}", "CONV#"):
        forget(sub, r["sk"][5:])
    _delete(_query(f"USER#{sub}", "RECENT#"))
