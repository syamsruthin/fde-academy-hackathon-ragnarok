"""Payable amount and approver, in code. Every step records the rule and the clause it comes from."""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import date
import re

from . import db, rules


def inr(n) -> str:
    s = str(int(round(n)))
    if len(s) <= 3:
        return s
    head, tail, parts = s[:-3], s[-3:], []
    while len(head) > 2:
        parts.insert(0, head[-2:]); head = head[:-2]
    return ",".join(([head] if head else []) + parts) + "," + tail


@dataclass
class Result:
    amount: int
    version: str
    wording_file: str
    steps: list = field(default_factory=list)       # human-readable lines
    sources: list = field(default_factory=list)     # citation strings
    warnings: list = field(default_factory=list)
    total_loss: bool = False
    rejected: bool = False


def months_between(start: str, end: str) -> int:
    a, b = date.fromisoformat(start), date.fromisoformat(end)
    m = (b.year - a.year) * 12 + (b.month - a.month)
    if b.day < a.day:
        m -= 1
    return max(m, 0)


def years_between(start: str, end: str) -> int:
    return months_between(start, end) // 12


def addons(c: dict) -> set[str]:
    return {a.strip().upper() for a in (c.get("addons") or "").split(",") if a.strip()}


def nil_dep_applies(c: dict) -> tuple[bool, str]:
    """Add-on clause N3: the first two own-damage claims intimated in the policy year, rejected ones not counted."""
    rows = db.q("""SELECT claim_no, intimation_date, status FROM claims WHERE policy_no=? AND status != 'rejected'
                   AND intimation_date >= ? AND intimation_date <= ? ORDER BY intimation_date, claim_no""",
                (c["policy_no"], c["start_date"], c["end_date"]))
    order = [r["claim_no"] for r in rows]
    n = order.index(c["claim_no"]) + 1 if c["claim_no"] in order else len(order) + 1
    return n <= 2, f"this is claim {n} in the policy year"


def payable(claim_no: str) -> Result:
    c = db.claim(claim_no)
    if not c:
        raise KeyError(claim_no)
    w = rules.wording_for(c["start_date"])
    groups, bands = w.groups, w.metal_bands
    r = Result(0, w.version, w.file)
    wf = w.file
    r.steps.append(f"Policy started {c['start_date']}, so wording {w.version} applies (clause A2).")
    r.sources += [f"{wf}, clause A2"]
    if c.get("wording_version") and c["wording_version"] != w.version:
        r.warnings.append(f"The policy record says {c['wording_version']}, but its start date selects {w.version}; the start date governs.")
    # Rate card addendum (RC-2027-01): replaces Schedule A for policies starting on or after its date (its paragraph 1-2)
    sched = f"{wf}, Schedule A"
    for a in rules.addendum():
        if a.get("effective_from") and c["start_date"] >= a["effective_from"] and a["groups"] and a["metal_bands"]:
            groups, bands, sched = a["groups"], a["metal_bands"], f"{a['file']}, revised Schedule A"
            r.steps.append(f"The policy started on or after {a['effective_from']}, so the depreciation rates of {a['file']} replace Schedule A.")
    if c["status"] == "rejected":
        r.steps.append(f"The claim was rejected ({c.get('rejection_reason') or 'reason on file'}), so nothing is payable.")
        r.sources += ["database: claims"]
        r.rejected = True
        return r
    ad = addons(c)
    its = db.items(claim_no)
    age = months_between(c["registration_date"], c["loss_date"])
    r.steps.append(f"Car age at loss: {age} completed months (clause B5).")

    # Constructive total loss test on the estimate before depreciation (clause C7)
    gross = sum(i["part_cost"] + i["labour_cost"] for i in its)
    deductible = next(a for cc, a in sorted(w.deductible, key=lambda x: (x[0] is None, x[0] or 0)) if cc is None or c["engine_cc"] <= cc)
    vol = c.get("voluntary_deductible") or 0
    if gross > w.total_loss_share * c["idv"]:
        r.total_loss = True
        r.amount = max(int(round(c["idv"] - deductible - vol)), 0)
        r.steps.append(f"Repair cost ₹{inr(gross)} exceeds {int(w.total_loss_share*100)}% of the IDV ₹{inr(c['idv'])}: constructive total loss (clause C7).")
        r.steps.append(f"IDV ₹{inr(c['idv'])} less compulsory deductible ₹{inr(deductible)} and voluntary deductible ₹{inr(vol)} = ₹{r.amount:,}.")
        r.sources += [f"{wf}, clause C7", f"{wf}, Schedule B", "database: claims, claim_items, policies"]
        _notes(c, r)
        return r

    zd, zd_note = ("ZD" in ad), ""
    if zd:
        ok, zd_note = nil_dep_applies(c)
        car_age_at_start = months_between(c["registration_date"], c["start_date"])
        if car_age_at_start > 60:
            r.warnings.append("Nil Depreciation was sold on a car older than 5 years at policy start (add-on clause N4).")
        if not ok:
            zd = False
            r.steps.append(f"Nil Depreciation does not apply: {zd_note}, and it covers only the first two (add-on clause N3).")
            r.sources.append("03_Addon_Covers_Wording.pdf, clause N3")
        else:
            r.steps.append(f"Nil Depreciation applies ({zd_note}); tyres, tubes and batteries still depreciate (add-on clauses N1, N2).")
            r.sources += ["03_Addon_Covers_Wording.pdf, clause N1", "03_Addon_Covers_Wording.pdf, clause N2"]

    parts = labour = cons = 0
    for i in its:
        mat = (i["material"] or "").lower()
        labour += i["labour_cost"]
        if mat == "consumable":
            cons += i["part_cost"]
            continue
        if c["cause"] == "flood_engine" and i["category"] == "engine" and "EP" not in ad:
            r.steps.append(f"{i['part_name']}: water damage to the engine is excluded without Engine Protect (clause E4).")
            labour -= i["labour_cost"]
            continue
        if mat == "metal":
            rate, why = rules.metal_rate(bands, age)
        else:
            rate, why = rules.group_rate(groups, mat)
            if rate is None:
                rate, why = 0.0, "no rate found"
                r.warnings.append(f"No depreciation group found for material '{mat}'.")
        exempt = zd and mat not in ("tyre", "tube", "battery")
        if exempt:
            rate = 0.0
        net = i["part_cost"] * (1 - rate)
        parts += net
        r.steps.append(f"{i['part_name']} ({mat}): ₹{inr(i['part_cost'])} less {int(round(rate*100))}% = ₹{inr(net)}"
                       + (" (Nil Depreciation)" if exempt else "") + f"; labour ₹{inr(i['labour_cost'])}.")
    r.sources += [sched, f"{wf}, clause C3"]
    if cons:
        if "CON" in ad:
            cap = w.consumables_cap
            paid = min(cons, cap) if cap else cons
            r.steps.append(f"Consumables ₹{inr(cons)} paid under the Consumables add-on" + (f", capped at ₹{inr(cap)} (clause C4A)." if cap and cons > cap else " (clause C4A)."))
            r.sources.append(f"{wf}, clause C4A")
            cons = paid
        else:
            r.steps.append(f"Consumables ₹{inr(cons)} not payable without the Consumables add-on (clause C4).")
            r.sources.append(f"{wf}, clause C4")
            cons = 0
    total = parts + labour + cons - deductible - vol
    r.amount = max(int(round(total + 1e-9)), 0)
    r.steps.append(f"Parts after depreciation ₹{inr(parts)} + labour ₹{inr(labour)} + consumables ₹{inr(cons)} − compulsory deductible ₹{inr(deductible)} − voluntary deductible ₹{inr(vol)} = ₹{r.amount:,} (clause C8).")
    r.sources += [f"{wf}, clause C8", f"{wf}, Schedule B", "database: claims, claim_items, policies"]
    _notes(c, r)
    return r


def _notes(c: dict, r: Result):
    """Rules that don't change the amount but change how it is paid: cashless vs reimbursement (F4, bulletins),
    late intimation (F1: never changes the amount), KYC above ₹1,00,000 (circular LS/CL/2025/04)."""
    from .corpus import garage_events, chunks
    if c.get("mode") == "cashless" and c.get("garage_id"):
        ev = [e for e in garage_events() if e["garage_id"] == c["garage_id"] and e["from"] <= c["intimation_date"]]
        if ev and not ev[-1]["cashless"]:
            r.warnings.append(f"Garage {c['garage_id']} was suspended from the cashless network from {ev[-1]['from']} (weekly bulletin), "
                              f"so this claim is settled as a reimbursement to the insured, not cashless (clause F4). The amount is the same.")
            r.sources.append(f"{r.wording_file}, clause F4")
    if r.amount > 100000:
        kyc = next((ch for ch in chunks() if ch["doc_type"] == "circular" and ch["status"] == "in_force" and "PAN" in ch["text"]
                    and re.search(r"above ₹\s?1,00,000", ch["text"])), None)
        if kyc:
            r.warnings.append("The payment is above ₹1,00,000, so PAN and one address proof are collected from the payee first "
                              f"({kyc['file'].replace('.pdf', '')}).")


def approver(claim_no: str, amount: int | None = None, total_loss: bool | None = None) -> dict:
    """SOP section 5 limits, varied by any circular in force for the claim's region and cause (manual 8.1, 8.2, 8.3)."""
    c = db.claim(claim_no)
    if amount is None or total_loss is None:
        res = payable(claim_no)
        amount, total_loss = res.amount, res.total_loss
    lim = dict(rules.approval_limits())
    src = [lim.pop("_source", "04_Claims_Desk_SOP.docx, section 5")]
    if total_loss:
        return {"role": "Head of Claims", "why": "every constructive total loss goes to the Head of Claims (manual 8.3)",
                "sources": src + ["16_Motor_Claims_Manual_2026.pdf, section 8.3"], "amount": amount}
    from .circulars import approval_override
    ov = approval_override(c)
    why_extra = ""
    if ov:
        lim["Claims Executive"] = ov["executive_limit"]
        src = [ov["source"]] + src
        why_extra = f", because {ov['circular']} lowers the executive limit to ₹{inr(ov['executive_limit'])} for these claims"
    for role in ("Claims Executive", "Claims Manager"):
        if amount <= lim.get(role, 0):
            return {"role": role, "why": f"the payable amount ₹{inr(amount)} is within the {role}'s limit of ₹{inr(lim[role])}{why_extra}",
                    "sources": src + ["16_Motor_Claims_Manual_2026.pdf, section 8.2"], "amount": amount}
    return {"role": "Head of Claims", "why": f"₹{inr(amount)} is above the Claims Manager's limit", "sources": src, "amount": amount}
