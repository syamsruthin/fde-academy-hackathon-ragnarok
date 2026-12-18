"""Rule-by-rule tests of the payout calculator (app/rag/calc.py), one or more edge cases per rule, on made-up claims so
each rule is tested on its own. Then the whole-database check: the calculator must reproduce the approved payable
amount of every approved or settled claim.

  python tools/calc_test.py
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.rag import calc, db

_real = (db.claim, db.items, db.q)
RESULTS = []


def run(claim: dict, items: list[dict], year_claims: list[dict] | None = None):
    base = {"claim_no": "CL-T", "policy_no": "LS-T", "start_date": "2026-10-15", "end_date": "2027-10-14", "loss_date": "2026-12-01",
            "intimation_date": "2026-12-01", "registration_date": "2024-11-15", "engine_cc": 1200, "idv": 500000,
            "voluntary_deductible": 0, "addons": "", "cause": "collision", "status": "assessed", "mode": "reimbursement",
            "garage_id": None, "wording_version": None, "loss_city": "Pune"}
    c = {**base, **claim}
    its = [{"part_name": i.get("name", i["material"]), "material": i["material"], "category": i.get("category", "body"),
            "part_cost": i.get("part", 0), "labour_cost": i.get("labour", 0)} for i in items]
    db.claim = lambda n: c if n == c["claim_no"] else _real[0](n)
    db.items = lambda n: its
    if year_claims is not None:
        db.q = lambda sql, args=(): [r for r in year_claims if r["status"] != "rejected"] if "FROM claims WHERE policy_no" in sql else _real[2](sql, args)
    try:
        return calc.payable(c["claim_no"])
    finally:
        db.claim, db.items, db.q = _real


def check(rule, case, got, want):
    ok = got == want
    RESULTS.append((rule, case, ok))
    print(f"{'PASS' if ok else 'FAIL'} {rule:28} {case:70} got {got!r} want {want!r}")


M = lambda part, labour=0: {"material": "metal", "part": part, "labour": labour}

# 1. Wording chosen by policy START date, not loss date (clause A2 of each wording; circulars 2026/02, 2026/31)
for start, want in [("2026-09-30", "v3"), ("2026-10-01", "v4"), ("2026-12-14", "v4"), ("2026-12-15", "v5"), ("2025-01-10", "v3")]:
    check("wording by start date", f"policy starts {start}, loss 2026-12-16", run({"start_date": start, "loss_date": "2026-12-16"}, [M(1000)]).version, want)

# 2. Metal depreciation by car age in completed months (clause B5, Schedule A bands), boundaries
for reg, want in [("2026-06-01", 0), ("2026-05-31", 0), ("2026-05-01", 5), ("2025-12-01", 5), ("2025-11-01", 10), ("2016-12-01", 40), ("2016-11-01", 50)]:
    r = run({"registration_date": reg, "loss_date": "2026-12-01", "engine_cc": 1200}, [M(10000)])
    check("metal by car age", f"registered {reg}, loss 2026-12-01: amount reflects {want}%", r.amount, int(10000 * (1 - want / 100)) - 1500)

# 3. Plastic 50% in v3, 40% in v4/v5, 35% under RC-2027-01; glass 0; fibreglass 30% (25% from 2027); tyre 50%
P = lambda m: [{"material": m, "part": 10000}]
check("plastic rate", "v3 policy (started 2026-09-01)", run({"start_date": "2026-09-01"}, P("plastic")).amount, 5000 - 1000)
check("plastic rate", "v4 policy (started 2026-10-15)", run({}, P("plastic")).amount, 6000 - 1500)
check("plastic rate", "v5 policy (started 2026-12-20)", run({"start_date": "2026-12-20"}, P("plastic")).amount, 6000 - 1500)
check("2027 rate card", "policy starting 2027-01-05: plastic 35%", run({"start_date": "2027-01-05", "loss_date": "2027-02-01"}, P("plastic")).amount, 6500 - 1500)
check("2027 rate card", "policy starting 2027-01-05: fibreglass 25%", run({"start_date": "2027-01-05", "loss_date": "2027-02-01"}, P("fibreglass")).amount, 7500 - 1500)
check("glass, fibreglass, tyre", "glass 0%", run({}, P("glass")).amount, 10000 - 1500)
check("glass, fibreglass, tyre", "fibreglass 30%", run({}, P("fibreglass")).amount, 7000 - 1500)
check("glass, fibreglass, tyre", "tyre 50%", run({}, P("tyre")).amount, 5000 - 1500)
check("glass, fibreglass, tyre", "battery 50%", run({}, P("battery")).amount, 5000 - 1500)

# 4. Labour is never depreciated (clause C3)
check("labour not depreciated", "plastic part ₹10,000 + labour ₹4,000", run({}, [{"material": "plastic", "part": 10000, "labour": 4000}]).amount, 6000 + 4000 - 1500)

# 5. Two deductibles: compulsory by engine cc (Schedule B, version-specific) + voluntary (clause C6)
check("deductibles", "v4, 1,500 cc exactly: ₹1,500", run({"engine_cc": 1500}, [M(10000)]).amount, 9000 - 1500)
check("deductibles", "v4, 1,501 cc: ₹2,500", run({"engine_cc": 1501}, [M(10000)]).amount, 9000 - 2500)
check("deductibles", "v3, 1,200 cc: ₹1,000", run({"start_date": "2026-09-01"}, [M(10000)]).amount, 9000 - 1000)
check("deductibles", "v4 + voluntary ₹2,000", run({"voluntary_deductible": 2000}, [M(10000)]).amount, 9000 - 1500 - 2000)

# 6. Nil Depreciation: removes depreciation, not on tyres/tubes/batteries (N2), first two claims a year (N3), rejected not counted
yc = lambda *ids: [{"claim_no": i, "intimation_date": f"2026-11-0{k+1}", "status": s} for k, (i, s) in enumerate(ids)]
items = [{"material": "plastic", "part": 10000}, {"material": "tyre", "part": 4000}]
check("nil dep", "claim 1 of year: plastic 0%, tyre still 50%", run({"addons": "ZD"}, items, yc(("CL-T", "assessed"))).amount, 10000 + 2000 - 1500)
check("nil dep", "claim 3 of year: Schedule A in full", run({"addons": "ZD"}, items, yc(("A", "settled"), ("B", "settled"), ("CL-T", "assessed"))).amount, 6000 + 2000 - 1500)
check("nil dep", "claim 3 but an earlier one rejected: still covered", run({"addons": "ZD"}, items, yc(("A", "rejected"), ("B", "settled"), ("CL-T", "assessed"))).amount, 10000 + 2000 - 1500)
check("nil dep", "deductibles still apply (N5)", run({"addons": "ZD", "voluntary_deductible": 1000}, [M(10000)], yc(("CL-T", "assessed"))).amount, 10000 - 1500 - 1000)

# 7. Total loss: repair estimate (parts + consumables + labour, before depreciation) above 75% of IDV (clause C7)
tl = lambda part, idv: run({"idv": idv}, [{"material": "metal", "part": part}])
check("total loss", "estimate exactly 75% of IDV: repair basis", (tl(75000, 100000).total_loss, tl(75000, 100000).amount), (False, 67500 - 1500))
check("total loss", "estimate 75.01% of IDV: IDV less deductibles", (tl(75010, 100000).total_loss, tl(75010, 100000).amount), (True, 100000 - 1500))
r = run({"idv": 100000, "voluntary_deductible": 2500}, [{"material": "metal", "part": 70000, "labour": 4000}, {"material": "consumable", "part": 2000}])
check("total loss", "consumables and labour count toward 75% (76,000 > 75,000)", (r.total_loss, r.amount), (True, 100000 - 1500 - 2500))

# 8. Consumables: none without the add-on (C4); in full under v3/v4 (C4A); capped at ₹5,000 under v5
cons = [{"material": "consumable", "part": 6800}]
check("consumables", "no CON add-on", run({}, cons).amount, 0)
check("consumables", "CON, v4: in full", run({"addons": "CON"}, cons).amount, 6800 - 1500)
check("consumables", "CON, v5: capped at ₹5,000", run({"addons": "CON", "start_date": "2026-12-16"}, cons).amount, 5000 - 1500)

# 9. Water damage to the engine excluded without Engine Protect (E4); paid with it (P1), depreciation still applies (P2)
eng = [{"material": "metal", "category": "engine", "part": 20000, "labour": 5000}, {"material": "plastic", "part": 1000}]
check("engine protect", "flood_engine, no EP: engine part and labour excluded", run({"cause": "flood_engine"}, eng).amount, max(600 - 1500, 0))
check("engine protect", "flood_engine with EP: paid less depreciation", run({"cause": "flood_engine", "addons": "EP"}, eng).amount, 18000 + 5000 + 600 - 1500)

# 10. Never below zero; rounded to the nearest rupee (clause C8)
check("floor and rounding", "small claim below deductible gives 0", run({}, [M(1000)]).amount, 0)
check("floor and rounding", "₹10,005 metal at 10% = 9,004.5 → 9,005 less 1,500", run({}, [M(10005)]).amount, 7505)

# 11. Rejected claim pays nothing
check("rejected claim", "status rejected", (run({"status": "rejected"}, [M(10000)]).rejected), True)

# 12. Suspended garage: cashless becomes reimbursement, amount unchanged (F4, bulletins)
r = run({"mode": "cashless", "garage_id": "G-114", "intimation_date": "2026-11-20"}, [M(10000)])
check("suspended garage", "G-114 cashless after 12 Nov 2026 suspension", any("reimbursement" in w for w in r.warnings) and r.amount == 7500, True)
r = run({"mode": "cashless", "garage_id": "G-114", "intimation_date": "2026-11-01"}, [M(10000)])
check("suspended garage", "G-114 cashless before the suspension: no note", any("reimbursement" in w for w in r.warnings), False)

# 13. KYC note above ₹1,00,000 (circular 2025/04), no change to the amount
check("KYC above 1 lakh", "payable ₹1,08,500", any("PAN" in w for w in run({}, [M(122222)]).warnings), True)

# 14. Approver: SOP section 5 limits; every total loss to the Head of Claims (manual 8.3); circular 44 for West-3 flood claims
check("approver", "total loss → Head of Claims", calc.approver("CL-26-0002235", 50000, True)["role"], "Head of Claims")
check("approver", "ordinary claim ₹54,400 → Claims Executive (SOP 5)", calc.approver("CL-26-0002235")["role"], "Claims Executive")
check("approver", "West-3 flood claim ₹1,09,200 → Claims Manager (circular 44)", calc.approver("CL-26-0003895")["role"], "Claims Manager")

# Whole database: every approved or settled claim
rows = db.q("SELECT claim_no, payable_amount FROM claims WHERE status IN ('approved','settled') AND payable_amount IS NOT NULL")
bad = [x["claim_no"] for x in rows if abs(calc.payable(x["claim_no"]).amount - x["payable_amount"]) > 1]
check("whole database", f"{len(rows)} approved/settled claims match the database", len(bad), 0)

ok = sum(1 for *_, o in RESULTS if o)
print(f"\n{ok} of {len(RESULTS)} calculator checks pass")
sys.exit(0 if ok == len(RESULTS) else 1)
