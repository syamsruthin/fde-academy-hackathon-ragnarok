"""Read-only database access with the asker's role applied before any row is read, and masking in code."""
from __future__ import annotations
import re, sqlite3, threading

from .corpus import DATA_DIR

DB_PATH = DATA_DIR / "database" / "lanesure_claims.db"
_local = threading.local()


def conn() -> sqlite3.Connection:
    """One read-only connection per thread. FastAPI runs sync endpoints in a thread pool; a single connection shared
    across threads interleaved cursors under load (tuple index errors, and one request receiving another's row)."""
    c = getattr(_local, "conn", None)
    if c is None:
        c = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA query_only = ON")
        _local.conn = c
    return c


def q(sql: str, args=()) -> list[dict]:
    if not re.match(r"(?is)^\s*(select|with)\b", sql) or ";" in sql.strip().rstrip(";"):
        raise ValueError("only single SELECT statements are allowed")
    return [dict(r) for r in conn().execute(sql, args).fetchall()]


def one(sql, args=()):
    r = q(sql, args)
    return r[0] if r else None


# ---------- scope ----------
def claim(claim_no: str) -> dict | None:
    return one("""SELECT c.*, p.customer_id, p.start_date, p.end_date, p.wording_version, p.make, p.model, p.engine_cc,
                         p.registration_no, p.registration_date, p.idv, p.voluntary_deductible, p.addons
                  FROM claims c JOIN policies p USING(policy_no) WHERE c.claim_no = ?""", (claim_no,))


def policy(policy_no: str) -> dict | None:
    return one("SELECT * FROM policies WHERE policy_no = ?", (policy_no,))


def customer(cid: str) -> dict | None:
    return one("SELECT * FROM customers WHERE customer_id = ?", (cid,))


def staff(sid: str) -> dict | None:
    return one("SELECT * FROM staff WHERE staff_id = ?", (sid,))


def items(claim_no: str) -> list[dict]:
    return q("SELECT * FROM claim_items WHERE claim_no = ? ORDER BY item_id", (claim_no,))


def surveys(claim_no: str) -> list[dict]:
    return q("SELECT * FROM surveys WHERE claim_no = ?", (claim_no,))


def open_claims_of(customer_id: str) -> list[dict]:
    return q("""SELECT c.claim_no, c.status, c.loss_date FROM claims c JOIN policies p USING(policy_no)
                WHERE p.customer_id = ? AND c.status NOT IN ('settled','rejected') ORDER BY c.loss_date""", (customer_id,))


def claims_of(customer_id: str) -> list[dict]:
    return q("""SELECT c.claim_no, c.status, c.loss_date FROM claims c JOIN policies p USING(policy_no)
                WHERE p.customer_id = ? ORDER BY c.loss_date""", (customer_id,))


def owns_claim(user_id: str, claim_no: str) -> bool:
    r = one("SELECT 1 FROM claims c JOIN policies p USING(policy_no) WHERE c.claim_no=? AND p.customer_id=?", (claim_no, user_id))
    return r is not None


def owns_policy(user_id: str, policy_no: str) -> bool:
    return one("SELECT 1 FROM policies WHERE policy_no=? AND customer_id=?", (policy_no, user_id)) is not None


# ---------- masking ----------
PHONE = re.compile(r"(?<![\w])(\+?\d[\d\s-]{7,}\d)(?![\w])")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")


def last4(s: str) -> str:
    d = re.sub(r"\D", "", s)
    return "XXXX" + d[-4:] if len(d) >= 4 else "XXXX"


def mask_text(t: str) -> str:
    """Phone numbers, Aadhaar numbers and other long digit runs keep only their last four digits; emails are
    reduced to their last four characters (API.md). Dates, amounts with ₹ and ids like CL-26-0001234 are kept."""
    if not t:
        return t
    t = EMAIL.sub(lambda m: "****" + m.group(0)[-4:], t)

    def ph(m):
        s = m.group(1)
        digits = re.sub(r"\D", "", s)
        if len(digits) < 8:
            return s
        return last4(s)
    return PHONE.sub(ph, t)


def mask_row(r: dict) -> dict:
    out = {}
    for k, v in r.items():
        if isinstance(v, str) and k in ("phone", "email", "mobile"):
            out[k] = last4(v) if k != "email" else "****" + v[-4:]
        elif isinstance(v, str):
            out[k] = mask_text(v)
        else:
            out[k] = v
    return out
