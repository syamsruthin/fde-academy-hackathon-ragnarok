"""Document-level metadata: what each file is, how much authority it has, and when and where it applies.

The precedence order follows the Motor Claims Manual, section 2:
  2.1 governing wording > manual, SOP, bulletin, FAQ, brochure
  2.2 a circular in force > manual and SOP, for its period, places and claims
  2.3 a later circular prevails where it replaces or withdraws an earlier one
  2.4 tracked changes are proposals          2.5 DRAFT or archived documents have no effect
  2.6 regional memos apply only in their region   2.7 other insurers' documents are never LaneSure rules
  2.8 unreadable documents are never inferred     2.9 bulletins report; the document reported on wins
"""
from __future__ import annotations
import re
from datetime import date, datetime

# Higher number = more authority when two in-force sources disagree.
AUTHORITY = {
    "wording": 100, "addon_wording": 100, "rate_addendum": 95, "circular": 90, "manual": 80, "regional_memo": 78,
    "sop": 70, "rate_table": 70, "labour_rate_card": 70, "surveyor_guidelines": 65, "grievance_policy": 65,
    "garage_list": 60, "bulletin": 55, "approval_email": 40, "call_transcript": 30, "claim_evidence": 50,
    "siu_report": 60, "audit_report": 50, "faq": 10, "brochure": 5, "other_insurer": 0, "not_claims": 0,
}

REGIONS = {"West-3": ["Pune", "Kolhapur", "Satara"], "North-2": ["Delhi", "Gurugram", "Noida", "Ghaziabad"]}

MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
DATE_RX = re.compile(rf"(\d{{1,2}})\s+({MONTHS})\s+(\d{{4}})")
# How people type dates: "20 Aug 2026", "5th Sept, 2026", "Aug 20 2026". Kept apart from DATE_RX so ingestion is unchanged.
_MON = "Jan|Feb|Mar|Apr|May|June?|July?|Aug|Sept?|Oct|Nov|Dec"
TYPED_RX = re.compile(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?({MONTHS}|{_MON})\.?,?\s+(\d{{4}})\b|"
                      rf"\b({MONTHS}|{_MON})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+(\d{{4}})\b", re.I)


def parse_date(s: str) -> str | None:
    m = DATE_RX.search(s or "")
    if not m:
        return None
    return datetime.strptime(f"{m.group(1)} {m.group(2)} {m.group(3)}", "%d %B %Y").date().isoformat()


def typed_date(s: str) -> str | None:
    """A date in a question, with short or full month names; an impossible date such as 31 June gives None."""
    m = TYPED_RX.search(s or "")
    if not m:
        return None
    d, mon, y = (m.group(1), m.group(2), m.group(3)) if m.group(1) else (m.group(5), m.group(4), m.group(6))
    try:
        return datetime.strptime(f"{d} {mon[:3].title()} {y}", "%d %b %Y").date().isoformat()
    except ValueError:
        return None


def classify(rel: str) -> dict:
    """Metadata known from the path alone. rel is the path under documents/."""
    name = rel.split("/")[-1]
    low = rel.lower()
    m = {"doc_type": "not_claims", "status": "in_force", "region": "all", "restricted": "none", "version": None,
         "loader": None, "split": "clause"}
    if low.startswith("_archive/"):
        m["status"] = "draft" if "draft" in low else "superseded"
        m["archived"] = True
    if "draft" in low:
        m["status"] = "draft"
    if low.startswith("21_other_insurers/"):
        m.update(doc_type="other_insurer", status="other_insurer")
    elif re.search(r"policy_wording_private_car_v(\d)", low):
        m.update(doc_type="wording", version="v" + re.search(r"_v(\d)", low).group(1))
    elif "addon_covers_wording" in low:
        m["doc_type"] = "addon_wording"
    elif "claims_desk_sop" in low:
        m.update(doc_type="sop", split="docx")
        if "under_review" in low:
            m["status"] = "proposed"
        v = re.search(r"_v(\d+\.\d+)", low)
        m["version"] = v.group(1) if v else None
    elif "surveyor_guidelines" in low:
        m["doc_type"] = "surveyor_guidelines"
    elif "rate_tables" in low:
        m.update(doc_type="rate_table", split="sheet")
    elif "network_garages" in low:
        m.update(doc_type="garage_list", split="row", as_of=parse_iso(name))
    elif "labour_rate_card" in low:
        m.update(doc_type="labour_rate_card", split="sheet")
    elif "customer_faq" in low:
        m.update(doc_type="faq", split="qa")
    elif "brochure" in low:
        m.update(doc_type="brochure", split="whole")
    elif low.startswith("10_circulars/"):
        m.update(doc_type="circular", split="whole")
    elif low.startswith("11_weekly_bulletins/"):
        m.update(doc_type="bulletin", split="bullet", issued=parse_iso(name))
    elif "approval_emails" in low:
        m.update(doc_type="approval_email", split="row", key="claim_no")
    elif "call_transcripts" in low:
        m.update(doc_type="call_transcript", split="h2")
    elif "grievance_redressal" in low:
        m["doc_type"] = "grievance_policy"
    elif "motor_claims_manual" in low:
        m.update(doc_type="manual", split="section")
    elif low.startswith("17_surveyor_field_notes/") or low.startswith("18_customer_letters/") \
            or low.startswith("28_customer_chats/") or low.startswith("27_fax_inbox/") or low.startswith("19_helpline_recordings/"):
        m.update(doc_type="claim_evidence", split="whole")
        c = re.search(r"(CL-\d{2}-\d{7}|SV-\d{2}-\d{7})", name)
        if c:
            m["claim_no"] = c.group(1).replace("SV-", "CL-")
    elif "rate_card_addendum" in low:
        m.update(doc_type="rate_addendum", split="whole")
    elif "garage_audit" in low:
        m.update(doc_type="audit_report", split="whole")
    elif "siu_case_summaries" in low:
        m.update(doc_type="siu_report", split="siu", restricted="siu")
    elif "it_service_desk" in low:
        m.update(doc_type="not_claims", split="row", restricted="it_internal", key="ticket")
    elif low.startswith("29_regional_memos/"):
        m.update(doc_type="regional_memo", split="whole")
        r = re.search(r"(NR|WR)-?(\d)", name)
        if r:
            m["region"] = ("North-" if r.group(1) == "NR" else "West-") + r.group(2)
    elif "facilities_notice" in low:
        m.update(doc_type="not_claims", split="whole")
    elif low.endswith("readme.md"):
        m.update(doc_type="not_claims", split="whole")
    m["authority"] = AUTHORITY.get(m["doc_type"], 0)
    return m


def parse_iso(name: str) -> str | None:
    m = re.search(r"(\d{4}-\d{2}-\d{2})", name)
    return m.group(1) if m else None


def enrich_from_text(meta: dict, text: str) -> dict:
    """Metadata read from the content: effective dates, wording version range, circular scope and chain."""
    t = " ".join(text.split())
    dt = meta["doc_type"]
    if dt == "wording":
        eff = re.search(r"commence on or after (\d{1,2} \w+ \d{4})", t) or re.search(r"Effective (\d{1,2} \w+ \d{4})", t)
        if eff:
            meta["effective_from"] = parse_date(eff.group(1))
            meta["applies_to"] = f"policies starting on or after {eff.group(1)}"
        end = re.search(r"on or before (\d{1,2} \w+ \d{4})", t)
        if end:
            # not "effective_to": the wording still governs every policy that started before that date (clause A2),
            # and effective_to in the past would mark it lapsed
            meta["starts_until"] = parse_date(end.group(1))
            meta["applies_to"] += f" and on or before {end.group(1)}"
    if dt == "rate_addendum":
        eff = re.search(r"start on or after (\S+ \w+ \d{4})", t)
        meta["effective_from"] = parse_date(eff.group(1).replace("|", "1")) if eff else None
        meta["applies_to"] = "policies starting on or after " + (meta.get("effective_from") or "?")
    if dt == "circular":
        fn = re.search(r"LS-CL-(\d{4})-(\d+)", meta.get("_file", ""))
        num = re.search(r"Circular (LS/CL/\d{4}/\d+)", t)
        meta["circular_no"] = f"LS/CL/{fn.group(1)}/{fn.group(2)}" if fn else (num.group(1) if num else None)
        meta["issued"] = parse_date((re.search(r"Date:\s*([^.]+?\d{4})", t) or [None, ""])[1])
        to = re.search(r"To:\s*(.+?)\s+Subject:", t)
        meta["audience"] = to.group(1) if to else None
        subj = re.search(r"Subject:\s*(.+?)\s+1\.", t)
        meta["subject"] = subj.group(1) if subj else None
        meta["title"] = meta["subject"]
        eff = re.search(r"[Ww]ith effect from (\d{1,2} \w+ \d{4})", t)
        meta["effective_from"] = parse_date(eff.group(1)) if eff else meta["issued"]
        per = re.search(rf"between (\d{{1,2}} (?:{MONTHS}) \d{{4}}) and (\d{{1,2}} (?:{MONTHS}) \d{{4}})", t)
        if per:
            meta["covers_losses_from"], meta["covers_losses_to"] = parse_date(per.group(1)), parse_date(per.group(2))
        lap = re.search(rf"lapses on (\d{{1,2}} (?:{MONTHS}) \d{{4}})", t)
        if lap:
            meta["effective_to"] = parse_date(lap.group(1))
        meta["withdraws"] = sorted(set(re.findall(r"(LS/CL/\d{4}/\d+)[^.]*?is withdrawn", t)))
        meta["refers_to"] = sorted(set(re.findall(r"LS/CL/\d{4}/\d+", t)) - {meta.get("circular_no")})
        if re.search(r"replaces the limit", t):
            meta["replaces_rule"] = re.search(r"replaces the limit in ([^.]+?)(?: for|\.)", t).group(1)
        regions = [r for r, cities in REGIONS.items() if r in t or all(c in t for c in cities)]
        cities = sorted({c for cs in REGIONS.values() for c in cs if c in t} | set(re.findall(r"in (Kolhapur|Sangli|Mumbai)", t)))
        if regions:
            meta["region"] = regions[0]
        if cities:
            meta["cities"] = cities
    if dt == "regional_memo":
        meta["issued"] = parse_date(t)
    if dt == "faq":
        u = re.search(r"last updated (\d{1,2} \w+ \d{4})", text)
        meta["issued"] = parse_date(u.group(1)) if u else None
    return meta


def apply_circular_chain(docs: list) -> None:
    """Marks circulars withdrawn by a later circular, and lapsed circulars, as not in force on the scenario date."""
    from .core import TODAY
    by_no = {d.meta.get("circular_no"): d for d in docs if d.meta.get("doc_type") == "circular"}
    for d in by_no.values():
        for w in d.meta.get("withdraws", []):
            if w in by_no:
                tgt = by_no[w].meta
                eff = d.meta.get("effective_from") or d.meta.get("issued")
                tgt["withdrawn_by"], tgt["effective_to"] = d.meta["circular_no"], eff
                if eff and eff <= TODAY:
                    tgt["status"] = "withdrawn"
        if d.meta.get("effective_to") and d.meta["effective_to"] < TODAY and d.meta["status"] == "in_force":
            d.meta["status"] = "lapsed"
