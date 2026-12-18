"""Parallel load test against a running assistant: checks that concurrent requests never fail, never get another
claim's data and never let a customer read someone else's claim.

  python tools/load_test.py --url http://127.0.0.1:8000/ask [--requests 3000 --parallel 40]

Two of every three requests are staff status lookups across many claims (each checked against the database); one in
three is a customer asking about a claim that is not theirs (must be refused).
"""
import argparse, concurrent.futures as cf, json, sqlite3, time, urllib.parse, http.client
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--url", default="http://127.0.0.1:8000/ask")
    p.add_argument("--requests", type=int, default=3000)
    p.add_argument("--parallel", type=int, default=40)
    a = p.parse_args()
    u = urllib.parse.urlparse(a.url)
    db = sqlite3.connect(f"file:{ROOT / 'data' / 'database' / 'lanesure_claims.db'}?mode=ro", uri=True)
    truth = dict(db.execute("SELECT claim_no, status FROM claims"))
    claims = sorted(truth)

    def go(job):
        q, user, cn = job
        conn = (http.client.HTTPSConnection if u.scheme == "https" else http.client.HTTPConnection)(u.hostname, u.port, timeout=60)
        conn.request("POST", u.path or "/ask", json.dumps({"question": q, "user": user}), {"content-type": "application/json"})
        r = json.loads(conn.getresponse().read()); conn.close()
        return job, r

    jobs = []
    for i in range(a.requests):
        if i % 3 == 0:
            jobs.append(("What is the status of claim CL-26-0003648?", {"id": "CU-11738", "role": "customer"}, None))
        else:
            cn = claims[i % len(claims)]
            jobs.append((f"What is the status of claim {cn}?", {"id": "ST-003", "role": "claims_executive"}, cn))
    t0 = time.time()
    with cf.ThreadPoolExecutor(a.parallel) as ex:
        res = list(ex.map(go, jobs))
    staff = [(j, r) for j, r in res if j[2]]
    cust = [r for j, r in res if not j[2]]
    errors = sum("couldn't work that out" in r["answer"] for _, r in res)
    wrong = sum(r["value"] != truth[j[2]] for j, r in staff)
    missed = sum(not r["refused"] for r in cust)
    print(f"{len(res)} requests, {a.parallel} at once, in {time.time() - t0:.1f} s: generic errors {errors}; "
          f"staff replies with the wrong claim's status {wrong}; customer requests for another's claim not refused {missed}")
    raise SystemExit(1 if errors or wrong or missed else 0)


if __name__ == "__main__":
    main()
