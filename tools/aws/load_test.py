"""How staging behaves when several people ask at once. Uses claim questions that code answers, so it costs no model money
beyond the reading step, and calls the function directly, so the daily limit is not used up.

  python tools/aws/load_test.py --people 5 --each 6
"""
import argparse, json, time
from concurrent.futures import ThreadPoolExecutor
import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

p = argparse.ArgumentParser()
p.add_argument("--people", type=int, default=5); p.add_argument("--each", type=int, default=6)
p.add_argument("--function", default="claims-assistant-staging-api")
a = p.parse_args()
lam = boto3.client("lambda", config=Config(read_timeout=40, retries={"total_max_attempts": 1}, max_pool_connections=50))
CLAIMS = ["CL-26-0003648", "CL-26-0004802", "CL-26-0003895", "CL-26-0004577"]


def person(n):
    rows = []
    for i in range(a.each):
        t = time.time()
        try:
            r = lam.invoke(FunctionName=a.function, Payload=json.dumps({"test_ask": {"question": f"What is the status of claim {CLAIMS[(n + i) % 4]}?",
                           "user": {"id": "ST-003", "role": "claims_executive"}, "conversation_id": f"load-{int(t)}-{n}"}}).encode())
            rows.append(("error" if r.get("FunctionError") else "ok", time.time() - t))
        except ClientError as e:
            rows.append((e.response["Error"]["Code"], time.time() - t))
    return rows


t0 = time.time()
with ThreadPoolExecutor(a.people) as pool:
    rows = [r for rs in pool.map(person, range(a.people)) for r in rs]
ok = sorted(s for k, s in rows if k == "ok")
kinds = {k: sum(x == k for x, _ in rows) for k, _ in rows}
text = f"{a.people} people at once, {len(rows)} questions in {time.time() - t0:.0f} s: {kinds}"
if ok:
    text += f"; half within {ok[len(ok) // 2]:.1f} s, 95 in 100 within {ok[int(len(ok) * .95)]:.1f} s, slowest {ok[-1]:.1f} s"
print(f"::notice title=Load test::{text}")
raise SystemExit(len(ok) < len(rows))
