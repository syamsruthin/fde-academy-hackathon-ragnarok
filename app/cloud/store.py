"""Everything the AWS version keeps in DynamoDB. One table, and the key says what a row is (docs/aws/PLAN.md, Memory)."""
from __future__ import annotations
import os, time
from datetime import datetime, timedelta, timezone
from functools import lru_cache

IST = timezone(timedelta(hours=5, minutes=30))


@lru_cache(maxsize=1)
def table():
    import boto3
    from botocore.config import Config
    return boto3.resource("dynamodb", config=Config(connect_timeout=2, read_timeout=3, retries={"max_attempts": 3, "mode": "standard"})).Table(os.environ["TABLE"])


def profile(sub: str) -> dict | None:
    """Who a signed-in account is at LaneSure. Written by an operator only, so nobody can choose their own id or role."""
    item = table().get_item(Key={"pk": f"USER#{sub}", "sk": "PROFILE"}).get("Item")
    return {"id": item["lanesure_id"], "role": item["role"], "name": item.get("name", ""),
            **({"release_test": True} if item.get("release_test") else {})} if item else None


def take(what: str, limit: int) -> bool:
    """Count one use against today's limit; False when it is used up.

    The check and the count are one conditional write. Reading first and writing after would let two requests at the
    same moment both see 49 and both go through."""
    from botocore.exceptions import ClientError
    day = datetime.now(IST).date().isoformat()
    try:
        table().update_item(Key={"pk": f"LIMIT#{day}", "sk": what},
                            UpdateExpression="ADD used :one SET expires = :exp",
                            ConditionExpression="attribute_not_exists(used) OR used < :limit",
                            ExpressionAttributeValues={":one": 1, ":limit": limit, ":exp": int(time.time()) + 3 * 86400})
        return True
    except ClientError as e:
        if e.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return False
        raise
