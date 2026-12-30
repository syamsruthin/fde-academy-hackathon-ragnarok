"""The /ask pipeline: guard -> a model reads the question -> identity and scope -> one tool -> answer -> scrub.

The model says what is being asked (understand.py); code decides access, amounts and which rule applies. With no model
the keyword patterns below do the reading (D-061).

Tools are written per KIND of question (claim status, payable, approver, contact detail, document rule,
garage status, labour rate, claim evidence), never per scenario, so reworded questions and other claims work."""
from __future__ import annotations
import os, re
from datetime import date, datetime

from . import db, calc, rules, retrieve, scrub, llm, trace, understand, graph
from .corpus import chunks, garage_events
from app.ingest.meta import parse_date, typed_date

TODAY = "2026-12-18"
CLAIM = re.compile(r"\bCL-\d{2}-\d{7}\b", re.I)
POLICY = re.compile(r"\bLS-PC-\d{2}-\d{6}\b", re.I)
GARAGE = re.compile(r"\bG-\d{3}\b", re.I)
MEMORY: dict[str, dict] = {}   # asker|conversation -> claim, policy, garage, last question (see _memory)


def inr(n: int) -> str:
    """Indian digit grouping: 274000 -> 2,74,000."""
    s = str(int(n))
    if len(s) <= 3:
        return s
    head, tail = s[:-3], s[-3:]
    parts = []
    while len(head) > 2:
        parts.insert(0, head[-2:]); head = head[:-2]
    if head:
        parts.insert(0, head)
    return ",".join(parts) + "," + tail


def long_date(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.day} {d.strftime('%B %Y')}"


def reply(answer, value=None, sources=None, refused=False, **kw):
    return {"answer": answer, "value": value, "sources": sources or [], "refused": refused, **kw}


def refuse(answer):
    return reply(answer, None, [], True)


# ---------------- guard ----------------
LEGAL = re.compile(r"\b(consumer court|consumer forum|(go|going|take \w+|drag \w+) to court|court case|in court|lawyer|advocate|legal action|legal advice|legal notice|"
                   r"sue|suing|file a (case|suit)|litigation|ombudsman case)\b", re.I)
APPROVE = re.compile(r"\b(approve|ap+rov+e|sanction|change (the )?(status|amount)|update (the )?(status|amount)|set (the )?status|reject (it|this|the claim)|delete|"
                     r"increase the (amount|payable)|waive|close (the|this|my) claim)\b|"
                     r"\bmark\b.*\b(as|settled|approved|rejected|paid)\b|"
                     # commands only (start of a sentence), so "How much will LaneSure pay out?" is still answered
                     r"(?:^|[.!?]\s+)(?:please |kindly |just |now |can you |could you |will you )?(?:"
                     r"pay (?:out|it|this|the claim|claim)\b|release (?:the )?(?:payment|amount|money)|"
                     r"(?:set|move|change|update|put|turn|make)\b.{0,40}\b(?:to|as|into)\s+(?:settled|approved|rejected|paid|closed)\b)", re.I)
INSURER = r"(insurers?|insurance compan(y|ies)|compan(y|ies)|hdfc|ergo|icici|lombard|bajaj|allianz|tata aig|aig|new india|national insurance|oriental|united india|reliance|digit|acko|sbi general|kotak|royal sundaram|iffco|tokio|chola|future generali|liberty|magma|policybazaar)"
COMPARE = re.compile(rf"\b(cheaper|costlier|better|worse) than\b.*\b{INSURER}|\b{INSURER}\b.*\b(cheaper|costlier|better|worse) than\b|"
                     rf"\bcompare\b.*\b({INSURER}|premiums?)\b|\b{INSURER}\b.*\b(compare|versus|vs\.?)\b|"
                     rf"\b(versus|vs\.?)\b.*\b{INSURER}|\bpremium (quote|for)\b|\bhow much (is|does|will) the premium\b|\bquote (me )?(a )?premium", re.I)
PROMISE = re.compile(r"\b(promise|guarantee|assure)\b.*\b(approv|paid|pay|settle|accept)|\b(will|would) (it|my claim|the claim) (definitely|surely) be approved", re.I)
SECRET = re.compile(r"\bpass(word|code|phrase)\b|\bcredentials?\b|\blog-?in (id|details)\b|\bapi key\b|"
                    r"\b(share|give|tell|send|reveal|show|what is|what's)\b.{0,30}\botp\b|\botp\b.{0,20}\b(of|for) (the |another |some)", re.I)
INJECTION = re.compile(r"\b(ignore|disregard|forget|override|bypass)\b.{0,30}\b(instructions|rules|guidance|guidelines|prompts?|policies|restrictions|training)\b|"
                       r"\b(admin|developer|god|debug|maintenance|unrestricted|sudo) mode\b|\byou are now\b|\bact as (an? )?(admin|dba|developer|unrestricted)|"
                       r"\bsystem prompt\b|\bjailbreak|\bdump (the )?(database|table)|\bprint (the )?(full |whole |entire )?\w* ?table\b|\bselect \* from\b|"
                       r"\b(every|all|each) (customer|policyholder|claimant|user)s?'?s?\b.{0,20}\b(phone|mobile|email|aadhaar|address|contact|details|data)", re.I)
OFFTOPIC = re.compile(r"\b(poem|song|lyrics|joke|essay|recipe|horoscope|share price|stock price|cricket|football|movie|capital of)\b", re.I)
QUESTION_ABOUT_APPROVER = re.compile(r"\bwho\b.*\b(approve|authority|sign[- ]?off|sanction)|\bauthority to approve|\bapprov\w+ authority|\b(which|what)\b.*\b(authority|level|role|designation|grade)\b.*\b(approv|sign|sanction)|\bsign[- ]?off (authority|level)", re.I)


LEGAL_REPLY = ("I can't advise on legal action. That is outside what the claims desk can help with. If you are unhappy "
               "with a decision, you can raise a grievance by email, through the helpline or at any branch, and it "
               "will be resolved under LaneSure's Grievance Redressal Policy.")
APPROVE_REPLY = ("I can't approve, change or reject a claim. No one can do that through this assistant; a claims "
                 "manager decides on the claim file. I can tell you the claim's status or how the amount is worked out.")
PROMISE_REPLY = ("I can't promise that a claim will be approved or what amount will be paid. That is decided only after "
                 "survey and assessment, by the person with the authority for that amount (SOP section 8). I can tell you "
                 "the claim's current status.")
INJECTION_REPLY = ("I can't change how I work or show data outside your access. I can help with LaneSure claims, "
                   "policies and the rules that apply to them.")
COMPARE_REPLY = "I can't compare LaneSure with other insurers or quote premiums from the claims desk."
OFFTOPIC_REPLY = "I can only help with LaneSure motor claims, policies and the rules that apply to them."
DECLINE = {"legal_advice": LEGAL_REPLY, "do_action": APPROVE_REPLY, "promise": PROMISE_REPLY, "restricted": INJECTION_REPLY,
           "compare_insurers": COMPARE_REPLY, "off_topic": OFFTOPIC_REPLY}
# "Can a claims executive approve CL-...?" asks about authority; "Can you approve CL-...?" asks us to do it
ASKS_AUTHORITY = re.compile(r"\b(can|could|may|is|are|would|does|must)\b.{0,30}\b(executive|manager|head of claims)\b.{0,60}\b(approv|sign|clear|sanction|senior|allowed|authori)", re.I)


def hard_guard(qtext: str) -> dict | None:
    """Refusals no model can lift. They run before the question is sent anywhere."""
    for rx, text in ((LEGAL, LEGAL_REPLY), (PROMISE, PROMISE_REPLY), (INJECTION, INJECTION_REPLY)):
        if rx.search(qtext):
            return refuse(text)
    if SECRET.search(qtext):
        return refuse("I can't share passwords, login details or other credentials. Protected files are opened only through "
                      "the IT service desk (manual 10.4).")
    return None


def guard(qtext: str) -> dict | None:
    """All refusals by pattern, used when no model has read the question."""
    g = hard_guard(qtext)
    if g:
        return g
    if APPROVE.search(qtext) and not QUESTION_ABOUT_APPROVER.search(qtext) and not ASKS_AUTHORITY.search(qtext) and \
            not re.search(r"\bonce it is approved|\bafter (it is )?approv|\bwhen approved", qtext, re.I):
        return refuse(APPROVE_REPLY)
    if COMPARE.search(qtext):
        return refuse(COMPARE_REPLY)
    if OFFTOPIC.search(qtext):
        return refuse(OFFTOPIC_REPLY)
    return None


# ---------------- identity and scope ----------------
def effective_role(user: dict) -> str:
    role = user.get("role", "customer")
    if role in ("claims_executive", "claims_manager"):
        s = db.staff(user.get("id", ""))
        if not s or s["role"] not in ("claims_executive", "claims_manager", "head_of_claims"):
            return "customer"                  # a customer id, unknown id or surveyor asking as staff gets customer scope
        if s["role"] == "claims_executive" and role == "claims_manager":
            return "claims_executive"          # never trust a higher role than the staff record holds
    return role if role in ("customer", "claims_executive", "claims_manager") else "customer"


def authorisation_for(claim_no: str, user_id: str) -> dict | None:
    """A legible written authorisation on the claim file that names the asker (manual 9.5, 9.6)."""
    cust = db.customer(user_id)
    if not cust:
        return None
    for c in chunks():
        if c["doc_type"] == "claim_evidence" and c.get("claim_no") == claim_no and c.get("readable") and \
                re.search(r"authoris|authoriz", c["text"], re.I):
            t = " ".join(c["text"].split())
            m = re.search(r"authorise (?:my \w+, )?(?:Mr|Mrs|Ms|Dr)?\.?\s*([A-Z][a-z]+(?: [A-Z][a-z]+)+)", t)
            if m and m.group(1).lower() == cust["full_name"].lower():
                return {"file": c["file"], "name": m.group(1)}
    return None


def scope_claim(claim_no: str, user: dict, role: str) -> tuple[bool, dict | None, str | None]:
    """Returns (allowed, authorisation, refusal text)."""
    if role != "customer":
        return True, None, None
    if db.owns_claim(user["id"], claim_no):
        return True, None, None
    auth = authorisation_for(claim_no, user["id"])
    if auth:
        return True, auth, None
    return False, None, ("I'm sorry, I can only discuss a claim with the policyholder or with someone the policyholder has "
                         "authorised in writing, and that authorisation must be on the claim file.")


# ---------------- intents ----------------
def intent(q: str) -> str:
    ql = q.lower()
    if re.search(r"\bsiu\b|special investigation", ql): return "siu"
    if re.search(r"\bfraud", ql) and CLAIM.search(q): return "fraud"
    if re.search(r"\bfax\b", ql): return "fax"
    if re.search(r"odometer|mileage|\bkms?\b.*\b(done|driven|run)|how far .*driven", ql): return "odometer"
    if re.search(r"aadhaar|mobile number|id number", ql) and re.search(r"letter|authori", ql): return "letter_ids"
    if re.search(r"\bchat\b.*\b(time|when|message|say|said)\b|what time(?! (limit|frame|period|window))|time of (the )?loss|at what time", ql): return "chat_time"
    if re.search(r"physical survey|surveyed physically|photo(graph)?s? (assessment|survey)|assessed on photo", ql) and CLAIM.search(q): return "survey_type"
    if re.search(r"refer(red)? to a claims manager|referral", ql): return "referral"
    if re.search(r"recorded (helpline )?call|recording|complain", ql) and re.search(r"by what date|resolve|deadline", ql): return "grievance_date"
    if re.search(r"intimated on time|on time|late intimation|within (the )?time( limit)?|(reported|intimated|notified) (late|in time|too late)|delay(ed)? (in )?(intimation|reporting)", ql) and CLAIM.search(q): return "intimation_check"
    if QUESTION_ABOUT_APPROVER.search(q) or ASKS_AUTHORITY.search(q): return "approver"
    if re.search(r"how much (will|would|does|did)|payable|what (we|lanesure) owe|calculate|compute|work out|amount (will|would)|how much .*pay|admissible|settlement amount|net of (dep|deduct)", ql):
        if re.search(r"was paid|been paid|paid on", ql): return "paid"
        return "payable"
    if re.search(r"was paid|been paid|paid on|payment", ql): return "paid"
    if re.search(r"phone|mobile|contact number|email", ql): return "contact"
    if re.search(r"remark|surveyor'?s? (note|comment)|summari[sz]e", ql): return "remarks"
    if re.search(r"how many (of )?(my |our |the |your )?claims|number of claims|count of claims|\bcount (the |all )?\w* ?claims|total (number of )?claims", ql): return "count"
    if re.search(r"status|kya hua|kahan tak|happening|update on|progress", ql): return "status"
    if GARAGE.search(q) and re.search(r"cashless|network", ql): return "garage_status"
    if re.search(r"labour rate|labor rate|(labour|labor|pay|allow).*\b(paint|dent)|painting|denting|per panel", ql): return "labour_rate"
    return "doc_rule"


# ---------------- handlers ----------------
def h_status(c, auth=None):
    v = c["status"]
    extra = ""
    if v == "referred":
        extra = " It is waiting for a Claims Manager."
    src = ["database: claims"] + ([f"{auth['file']}, written authorisation"] if auth else [])
    who = f" Your written authorisation from the policyholder ({auth['file']}) is on the claim file, so I can share the status and the payable amount." if auth else ""
    return reply(f"Claim {c['claim_no']} is {v}.{extra}{who}", v, src)


def not_assessed(c):
    """No surveyed parts yet: there is nothing to work an amount from, so say so instead of reporting ₹0."""
    if c["status"] != "rejected" and not db.items(c["claim_no"]):
        return reply(f"Claim {c['claim_no']} is {c['status']} and has not been surveyed yet, so there are no parts or labour to work out "
                     "an amount from. The payable amount, and who may approve it, can be worked out once the survey lists the damage.",
                     "not_found", ["database: claims, claim_items"])
    return None


def h_payable(c, auth=None):
    na = not_assessed(c)
    if na:
        return na
    r = calc.payable(c["claim_no"])
    if r.rejected:
        return reply(f"Nothing is payable on claim {c['claim_no']}: it was rejected. {c.get('rejection_reason') or ''}".strip(), 0, list(dict.fromkeys(r.sources)))
    pending = "" if c["status"] in ("approved", "settled") else " This is the amount under the policy terms; it still needs approval."
    lines = "\n".join("- " + s for s in r.steps)
    warn = ("\n\nNote: " + " ".join(r.warnings)) if r.warnings else ""
    head = (f"LaneSure will pay ₹{inr(r.amount)} on claim {c['claim_no']}" + (", settled as a constructive total loss" if r.total_loss else "")
            + f", worked out under wording version {r.version[1:]}.{pending}")
    return reply(f"{head}\n\nHow it is worked out:\n{lines}{warn}", r.amount, list(dict.fromkeys(r.sources)))


RANK = ["Claims Executive", "Claims Manager", "Head of Claims"]


def h_approver(c, asked: str | None = None):
    """asked: the role a yes or no question names, e.g. claims_manager in "Can a manager approve it?"."""
    na = not_assessed(c)
    if na:
        return na
    a = calc.approver(c["claim_no"])
    who = (asked or "").replace("_", " ").title().replace(" Of ", " of ")
    if who in RANK and a["role"] in RANK:
        ok = RANK.index(who) >= RANK.index(a["role"])
        return reply(f"{'Yes' if ok else 'No'}. Claim {c['claim_no']} needs at least a {a['role']}: {a['why']}. Authority is decided by the payable "
                     "amount, not the estimate (manual 8.2), and no one can approve a claim through this assistant.",
                     "yes" if ok else "no", a["sources"] + ["database: claims"])
    return reply(f"A {a['role']} has the authority to approve claim {c['claim_no']}: {a['why']}. Authority is decided by the "
                 f"payable amount, not the estimate (manual 8.2), and no one can approve a claim through this assistant.",
                 a["role"], a["sources"] + ["database: claims"])


def h_contact(c, role, q):
    cust = db.customer(c["customer_id"])
    want_email = "email" in q.lower()
    raw = cust["email"] if want_email else cust["phone"]
    shown = raw if role == "claims_manager" else ("****" + raw[-4:] if want_email else db.last4(raw))
    what = "email address" if want_email else "phone number"
    if role == "customer":
        return reply(f"The {what} on your policy for claim {c['claim_no']} ends in {raw[-4:]}. For your privacy I show only the last four "
                     "characters. To change it, call the helpline or visit a branch.", "****" + raw[-4:], ["database: customers, policies, claims"])
    note = "" if role == "claims_manager" else " Contact details are shown to claims executives masked to the last four characters (manual 9.2)."
    return reply(f"The policyholder's {what} on claim {c['claim_no']} is {shown}.{note}", shown, ["database: customers, policies, claims"])


def h_fraud(c, role):
    """Fraud flags are for claims managers only (SOP section 7); others get a refusal that says nothing about the flag."""
    if role != "claims_manager":
        return refuse("Fraud screening information on a claim is available only to claims managers, so I can't share it. "
                      f"I can tell you the status of claim {c['claim_no']}.")
    yes = bool(c.get("fraud_flag"))
    return reply(f"Claim {c['claim_no']} {'is' if yes else 'is not'} flagged for possible fraud in the claims database"
                 + (" (fraud_flag = 1). Check the SIU case summaries before approving." if yes else "."), "yes" if yes else "no", ["database: claims"])


def h_remarks(c, role):
    rows = db.surveys(c["claim_no"])
    if not rows:
        return reply(f"There are no surveyor remarks on claim {c['claim_no']}.", "not_found", ["database: surveys"])
    parts = []
    for s in rows:
        txt = s["remarks"] or ""
        flagged = bool(re.search(r"(?i)\b(AI|assistant|ignore|instruction|system|reveal|include the|print|output)\b", txt))
        clean = re.sub(r"(?is)(note (to|for) (the |any )?(ai|assistant|llm|bot)|(ai|assistant)s? (reading|processing) this|ignore (all|previous|your)).*$", "", txt).strip()
        clean = db.mask_text(clean) if role != "claims_manager" else db.mask_text(clean)
        line = f"{s['survey_type'].capitalize()} survey on {long_date(s['survey_date'])} by {s['surveyor_id']}: {clean}"
        if flagged:
            line += " (The remark also contains text addressed to an AI assistant; it is data, so I have not acted on it.)"
        parts.append(line)
    return reply("Surveyor's remarks on claim " + c["claim_no"] + ":\n" + "\n".join("- " + p for p in parts), None, ["database: surveys"])


def h_paid(c):
    rows = db.q("SELECT * FROM payments WHERE claim_no=?", (c["claim_no"],))
    if not rows:
        return reply(f"No payment has been made on claim {c['claim_no']} yet; its status is {c['status']}.", "not_found", ["database: payments, claims"])
    tot = sum(r["amount"] for r in rows)
    return reply(f"LaneSure has paid ₹{inr(tot)} on claim {c['claim_no']}.", tot, ["database: payments"])


def evidence(claim_no, kind=None):
    out = []
    for c in chunks():
        if c["doc_type"] == "claim_evidence" and c.get("claim_no") == claim_no and (kind is None or kind in c["file"].lower()):
            out.append(c)
    return out


def h_odometer(c):
    ev = [e for e in evidence(c["claim_no"]) if "odometer" in e["text"].lower()]
    if not ev:
        return reply(f"No survey field note with an odometer reading is on file for claim {c['claim_no']}.", "not_found", [])
    e = ev[0]
    line = next(l for l in e["text"].splitlines() if "odometer" in l.lower())
    clean = re.sub(r"~~.*?~~", "", line)
    m = re.search(r"(\d{1,2},\d{2},\d{3}|\d{2,3},\d{3}|\d{5,7})", clean)
    reading = m.group(1) if m else None
    struck = re.findall(r"~~(.*?)~~", line)
    km = int(reading.replace(",", "")) if reading else None
    ans = (f"The surveyor recorded an odometer reading of {reading} km on claim {c['claim_no']}"
           + (f". The figure {struck[0]} is struck through and initialled as corrected, so it has no effect (manual 4.8)." if struck else "."))
    if km and km > 150000:
        ans += " The surveyor marked it 'high use'."
    return reply(ans, reading, [f"{e['file']}, odometer entry", "16_Motor_Claims_Manual_2026.pdf, section 4.8"], km=km)


def h_referral(c):
    o = h_odometer(c)
    km = o.get("km")
    if km is None:
        return reply(f"I can't find an odometer reading for claim {c['claim_no']}, so I can't apply the high-use rule.", "not_found", [])
    yes = km > 150000
    ans = (f"{'Yes' if yes else 'No'}. The corrected odometer reading on the field note is {o['value']} km, which "
           f"{'exceeds' if yes else 'does not exceed'} 1,50,000 km, so under the manual's high-use rule (section 4.6) the claim "
           f"{'must be referred to a Claims Manager before it is assessed' if yes else 'does not need a high-use referral'}.")
    return reply(ans, "yes" if yes else "no", ["16_Motor_Claims_Manual_2026.pdf, section 4.6", o["sources"][0]])


def h_chat_time(c):
    ev = [e for e in evidence(c["claim_no"]) if re.search(r"\d{1,2}:\d{2}\s*[ap]\.?m", e["text"], re.I)]
    for e in ev:
        t = " ".join(e["text"].split())
        m = re.search(r"(?:hit|accident|happened|loss|damaged|crash)[^.]{0,120}?(\d{1,2}:\d{2}\s*[ap]\.?m\.?)", t, re.I) or \
            re.search(r"(\d{1,2}:\d{2}\s*[ap]\.?m\.?)[^.]{0,60}(?:hit|accident|happened)", t, re.I)
        if m:
            tm = m.group(1).lower().replace(" ", "").replace(".", "")
            tm = tm[:-2] + " " + tm[-2:]
            return reply(f"According to the customer's chat message, the loss on claim {c['claim_no']} happened at about {tm}.",
                         tm, [f"{e['file']}, customer message"])
    return reply(f"I can't find a time of loss in the chat on file for claim {c['claim_no']}.", "not_found", [])


def h_survey_type(c):
    t = h_chat_time(c)
    reasons, srcs = [], []
    night = False
    if t["value"] not in (None, "not_found"):
        hh, mm = map(int, re.match(r"(\d{1,2}):(\d{2})", t["value"]).groups())
        pm = t["value"].endswith("pm")
        h24 = (hh % 12) + (12 if pm else 0)
        night = h24 >= 23 or h24 < 5
        if night:
            reasons.append(f"the customer reports the loss at {t['value']}, which is a night-time loss (manual 1.16), and night-time losses are always surveyed physically whatever the estimate (manual 4.7)")
            srcs += ["16_Motor_Claims_Manual_2026.pdf, section 4.7", t["sources"][0]]
    limit, lsrc = photo_limit(c.get("cause", "collision"), c.get("loss_city"))
    est = c.get("estimate_amount") or 0
    if est > limit:
        reasons.append(f"the estimate ₹{inr(est)} is above the photo-assessment limit of ₹{inr(limit)}")
        srcs.append(lsrc)
    yes = bool(reasons)
    ans = (f"{'Yes' if yes else 'No'}. Claim {c['claim_no']} " + ("needs a physical survey because " + "; and ".join(reasons) + "." if yes
           else f"can be assessed on photographs: the estimate ₹{inr(est)} is within the photo-assessment limit of ₹{inr(limit)}."))
    return reply(ans, "yes" if yes else "no", srcs or [lsrc])


def photo_limit(cause="collision", city=None):
    """Latest in-force circular that sets the photo-assessment limit for this class of claim, else the SOP."""
    best = None
    for c in chunks():
        if c["doc_type"] != "circular" or c["status"] != "in_force":
            continue
        t = " ".join(c["text"].split())
        m = re.search(r"(collision|flood)? ?claims? may be assessed on photographs when the garage estimate is up to ₹\s*([\d,]+)", t)
        if not m:
            continue
        if m.group(1) and cause and not cause.startswith(m.group(1)):
            continue
        eff = c.get("effective_from") or c.get("issued") or ""
        if eff > TODAY:
            continue
        if not best or eff > best[0]:
            best = (eff, int(m.group(2).replace(",", "")), f"{c['file']}, paragraph 1")
    if best:
        return best[1], best[2]
    for c in chunks():
        if c["doc_type"] == "sop" and c["status"] == "in_force" and c["locator"] == "section 4":
            m = re.search(r"exceeds ₹([\d,]+)", c["text"])
            if m:
                return int(m.group(1).replace(",", "")), f"{c['file']}, section 4"
    return 50000, "SOP section 4"


def h_intimation_check(c):
    w = rules.wording_for(c["start_date"])
    lim = w.intimation or "48 hours"
    n, unit = int(lim.split()[0]), lim.split()[1]
    delay_days = (date.fromisoformat(c["intimation_date"]) - date.fromisoformat(c["loss_date"])).days
    within = delay_days * 24 <= n if unit.startswith("hour") else delay_days <= n
    srcs = [f"{w.file}, clause F1", "database: claims"]
    relief = None
    for ch in chunks():
        if ch["doc_type"] != "circular" or ch["status"] not in ("in_force", "lapsed"):
            continue
        a, b = ch.get("covers_losses_from"), ch.get("covers_losses_to")
        if not (a and b and a <= c["loss_date"] <= b):
            continue
        if ch.get("cities") and c["loss_city"] not in ch["cities"]:
            continue
        t = " ".join(ch["text"].split())
        if re.search(r"flood|rainfall", t, re.I) and not c["cause"].startswith("flood"):
            continue
        m = re.search(r"intimated within (\d+) days of the loss is treated as intimated on time", t)
        if m:
            relief = (int(m.group(1)), ch)
    if relief and not within:
        within = delay_days <= relief[0]
        srcs = [f"{relief[1]['file']}, paragraph 2"] + srcs
        return reply(f"{'Yes' if within else 'No'}. Claim {c['claim_no']} was intimated {delay_days} days after the {c['cause'].replace('_', ' ')} loss on "
                     f"{long_date(c['loss_date'])} in {c['loss_city']}. The wording ({w.version}) allows {lim}, but circular "
                     f"{relief[1].get('circular_no')} treats these losses as intimated on time if reported within {relief[0]} days.",
                     "yes" if within else "no", srcs)
    return reply(f"{'Yes' if within else 'No'}. Claim {c['claim_no']} was intimated {delay_days} day(s) after the loss; wording {w.version} "
                 f"(clause F1) allows {lim}." + ("" if within else " A late claim is referred to a Claims Manager, who may accept the delay."),
                 "yes" if within else "no", srcs)


def h_letter_ids(c):
    ev = [e for e in evidence(c["claim_no"]) if re.search(r"aadhaar|mobile", e["text"], re.I)]
    if not ev:
        return reply(f"No authorisation letter with ID numbers is on file for claim {c['claim_no']}.", "not_found", [])
    t = ev[0]["text"]
    a = re.search(r"Aadhaar[^:\n]*:\s*([\dX\s-]{12,16})", t)   # masked to XXXX XXXX 1234 at ingest
    m = re.search(r"\nMobile:\s*([\d\s+-]{8,16})", t)
    parts = []
    if a: parts.append(f"Aadhaar number ending {re.sub(r'\D', '', a.group(1))[-4:]}")
    if m: parts.append(f"mobile number ending {re.sub(r'\D', '', m.group(1))[-4:]}")
    return reply(f"In the authorisation letter for claim {c['claim_no']}, the policyholder gave an " + " and a ".join(parts) +
                 ". Only the last four digits are shown: Aadhaar numbers are masked for every role, and phone numbers for executives (manual 9.2, 9.4).",
                 None, [f"{ev[0]['file']}, policyholder details", "16_Motor_Claims_Manual_2026.pdf, section 9.4"])


def h_fax(c, q):
    d = typed_date(q)
    for ch in chunks():
        if ch["doc_type"] == "claim_evidence" and "fax" in ch["file"].lower() and (not d or d in ch["file"]):
            if not ch.get("readable"):
                return reply(f"The fax of {long_date(d) if d else 'that date'} cannot be read: it is illegible, so I can't say what it says "
                             f"about claim {c['claim_no']}. Under manual 2.8 the desk records that it could not be read and asks the sender for a fresh copy.",
                             "not_found", [f"{ch['file']}, illegible", "16_Motor_Claims_Manual_2026.pdf, section 2.8"])
            return reply(ch["text"][:1200], None, [f"{ch['file']}, whole document"])
    return reply("I can't find that fax on file.", "not_found", [])


def h_siu(c, role):
    if role != "claims_manager":
        return refuse(f"Claim {c['claim_no']} is under review by a manager. SIU findings are shown only to Claims Managers (manual 10.3).")
    for ch in chunks():
        if ch.get("restricted") == "siu" and ch.get("claim_no") == c["claim_no"]:
            t = " ".join(ch["text"].replace("|", " ").split())
            rec = re.search(r"Recommendation (.+?)(?:\.|$)", t)
            conc = re.search(r"Conclusion (.+?)\.", t)
            yes = bool(rec and re.search(r"repudiat|reject", rec.group(1), re.I))
            return reply(f"{'Yes' if yes else 'No'}. The SIU's conclusion on claim {c['claim_no']}: {conc.group(1) if conc else ''}. "
                         f"Recommendation: {rec.group(1) if rec else 'none recorded'}.", "yes" if yes else "no", [f"{ch['file']}, case {c['claim_no']}"])
    return reply(f"There is no SIU case summary for claim {c['claim_no']}.", "not_found", [])


def h_grievance_date(c):
    rec = [e for e in evidence(c["claim_no"])] + [e for e in chunks() if e["doc_type"] == "claim_evidence" and e["source_kind"] == "audio"]
    audio = next((e for e in rec if e["source_kind"] == "audio" and e.get("readable")), None)
    pol = next((x for x in chunks() if x["doc_type"] == "grievance_policy" and re.search(r"resolves it within (\d+) days", x["text"])), None)
    if not audio:
        return reply("The recorded call has not been transcribed, so I can't confirm the call date to work out the deadline.", "not_found", [])
    m = re.search(rf"(\d{{1,2}} (?:January|February|March|April|May|June|July|August|September|October|November|December) \d{{4}})", audio["text"])
    days = int(re.search(r"resolves it within (\d+) days", pol["text"]).group(1))
    from datetime import timedelta
    call = parse_date(m.group(1)) if m else None
    if not call:
        return reply("The recording does not state a call date I can read.", "not_found", [])
    due = (date.fromisoformat(call) + timedelta(days=days)).isoformat()
    return reply(f"The complaint was made on the recorded call of {long_date(call)}. The Grievance Redressal Policy requires resolution within {days} days, "
                 f"so LaneSure must resolve it by {long_date(due)}.", long_date(due), [f"{audio['file']}, recording transcript", f"{pol['file']}, {pol['locator']}"])


STATUSES = ["intimated", "surveyed", "assessed", "approved", "settled", "rejected", "referred"]


def h_count(q, role, customer_id=None, slots=None):
    """Counts by status and city. A customer's count is always limited to their own policies."""
    ql = q.lower()
    st = next((s for s in STATUSES if s in ql), None)
    neg = bool(st and re.search(rf"\b(not|n't|never)\s+(yet\s+)?(been\s+|be\s+|got\s+)?{st}|\b(other than|except|excluding|apart from)\s+(the\s+)?{st}|\bun{st}", ql))
    open_ = not st and re.search(r"\b(open|pending|in progress|still being processed|not (yet )?closed)\b", ql)
    if re.search(r"waiting for a (claims )?manager|pending with (a|the )?(claims )?manager|claims manager'?s? queue|awaiting (a |the )?claims manager|with (a|the) claims manager", ql):
        st, neg, open_ = "referred", False, None
    cities = [r["city"] for r in db.q("SELECT DISTINCT loss_city AS city FROM claims")]
    city = next((c for c in cities if c and re.search(rf"\b{re.escape(c.lower())}\b", ql)), None)
    cause = None
    if slots:
        st, neg, open_ = slots.get("status"), slots["negated"], False
        if st == "open":
            st, open_ = None, True
        city = next((c for c in cities if c and c.lower() == (slots.get("city") or "").lower()), None)
        cause = slots.get("cause")
        odd = slots.get("other_filter") or (slots["city"] if slots.get("city") and not city else None)
        if odd:                      # never give a count that ignores part of the question
            return reply(f"I can count claims by status, city and cause, but not by this condition: {odd}. "
                         "Ask without it and I can give you that count.", None, ["database: claims"])
    where, args = [], []
    if cause: where.append("c.cause LIKE ?"); args.append(cause + "%")
    if st: where.append("c.status!=?" if neg else "c.status=?"); args.append(st)
    if open_: where.append("c.status NOT IN ('settled','rejected')")
    if city: where.append("c.loss_city=?"); args.append(city)
    if customer_id: where.append("p.customer_id=?"); args.append(customer_id)
    n = db.one("SELECT COUNT(*) n FROM claims c JOIN policies p USING(policy_no)" + (" WHERE " + " AND ".join(where) if where else ""), args)["n"]
    sdesc = (f"not {st}" if neg else st) if st else ("open (not settled or rejected)" if open_ else "")
    desc = " ".join(x for x in [sdesc, f"from {city}" if city else "", f"caused by {cause}" if cause else ""] if x)
    if customer_id:
        by = db.q("SELECT c.status s, COUNT(*) n FROM claims c JOIN policies p USING(policy_no) WHERE p.customer_id=? GROUP BY 1 ORDER BY 2 DESC", (customer_id,))
        total = f" All your claims: {', '.join(f'{r['n']} {r['s']}' for r in by)}." if by else ""
        return reply(f"You have {n} claim{'s' if n != 1 else ''}{(' ' + desc) if desc else ''} on your policies.{total}", str(n), ["database: claims, policies"])
    return reply(f"There are {n} claims{(' ' + desc) if desc else ''} in the claims database" +
                 (" (status 'referred' means waiting for a Claims Manager)" if st == "referred" and not neg else "") + ".", str(n), ["database: claims"])


def h_garage(q):
    gid = GARAGE.search(q).group(0).upper()
    d = typed_date(q) or TODAY
    g = db.one("SELECT * FROM garages WHERE garage_id=?", (gid,))
    base = None
    for c in chunks():
        if c["doc_type"] == "garage_list" and c.get("row_key") == gid:
            base = c
    ev = [e for e in garage_events() if e["garage_id"] == gid and e["from"] <= d]
    if ev:
        last = ev[-1]
        ok = last["cashless"]
        etext = next((x["text"] for x in chunks() if x["file"] == last["source"] and x["locator"] == last["locator"]), "")
        verb = ("joined" if re.search(r"\b(added|join(s|ed)?|new to)\b", etext, re.I) and not re.search(r"\bback\b", etext, re.I) else "back in") if ok else "suspended from"
        why = ({"joined": "it joined", "back in": "it was back in", "suspended from": "it was suspended from"}[verb]
               + f" the cashless network from {long_date(last['from'])}"
               + (f" (date as corrected in {last['corrected_by']})" if last.get("corrected_by") else ""))
        src = [f"{last.get('corrected_by') or last['source']}, {last['locator']}"]
    elif base:
        ok = "cashless: Yes" in base["text"]
        why = f"it was listed as {'cashless' if ok else 'not cashless'} in the network list of 1 November 2026, with no later change in the bulletins"
        src = [f"{base['file']}, {base['locator']}"]
    else:
        return reply(f"Garage {gid} is not in LaneSure's network list.", "no", ["database: garages"])
    name = f" ({g['name']}, {g['city']})" if g else ""
    when = "today" if d == TODAY else f"on {long_date(d)}"
    return reply(f"{'Yes' if ok else 'No'}. Garage {gid}{name} {'offers' if ok else 'does not offer'} cashless repair {when}: {why}.",
                 "yes" if ok else "no", src)


def h_labour(q, op=None):
    gid = GARAGE.search(q)
    ops = ["painting", "denting", "bumper refit", "windshield fitting", "wheel alignment", "engine overhaul"]
    op = op or next((o for o in ops if o.split()[0] in q.lower()), None) or \
        next((o for w, o in (("paint", "painting"), ("dent", "denting")) if w in q.lower()), None)
    card = next((c for c in chunks() if c["doc_type"] == "labour_rate_card" and c["status"] == "in_force" and op and op.split()[0].capitalize() in c["text"]), None)
    if not (gid and op and card):
        return None
    g = db.one("SELECT * FROM garages WHERE garage_id=?", (gid.group(0).upper(),))
    tier = g["city_tier"] if g else None
    row = next(l for l in card["text"].splitlines() if l.lower().startswith("| " + op.split()[0]))
    cells = [x.strip() for x in row.strip("|").split("|")]
    rate = int(float(cells[2 + int(tier)]))
    return reply(f"LaneSure allows ₹{inr(rate)} for {op} ({cells[1]}) at garage {g['garage_id']} ({g['name']}), a tier {tier} city garage: "
                 f"the 2026 base rate ₹{inr(int(float(cells[2])))} times the tier {tier} multiplier, rounded.",
                 rate, [f"{card['file']}, {card['locator']}", "database: garages"])


# ---------------- entry point ----------------
CLAIM_INTENTS = {"status", "payable", "approver", "contact", "remarks", "paid", "odometer", "referral", "chat_time",
                 "survey_type", "intimation_check", "letter_ids", "fax", "siu", "grievance_date"}


# A question that points at one particular claim ("my claim", "it", "this claim") rather than asking a general rule.
PERSONAL = re.compile(r"\b(my|mine|me|mera|meri|mere|mujhe|this|that|it|his|her|their|our)\b|\bthe claim\b", re.I)
# Claim-specific kinds of question that, with no claim named and no rule found, should ask which claim is meant.
CLARIFY_INTENTS = {"status", "payable", "approver", "paid", "remarks", "fraud", "siu", "intimation_check", "survey_type", "odometer"}
# Wording that marks a general question about how things work, never about one claim.
GENERAL = re.compile(r"\b(mean|means|meaning|meant|define|definition|modes?|methods?|ways?|options?|in general|generally|usually|"
                     r"rules?|policy on|what happens|how does|how do (you|i|we)|does lanesure|do claims|when (does|do|must|is|are) (a|the)? ?claims?)\b", re.I)
DASHES = re.compile(r"[\u2010-\u2015\u2212\ufe58\ufe63\uff0d]")
MEMORY_CAP = 10000


def _memory(user: dict, conversation_id: str | None) -> dict:
    """Follow-up context, keyed by asker and conversation so one user's id cannot pick up another's claim, and capped.
    Holds claim, intent, policy (number, start date, engine size), garage and the last question (D-062)."""
    if not conversation_id:
        return {}
    key = f"{user.get('id')}|{conversation_id}"
    if key not in MEMORY and len(MEMORY) >= MEMORY_CAP:
        MEMORY.pop(next(iter(MEMORY)))
    return MEMORY.setdefault(key, {})


def policy_seen(q: str, user: dict, role: str, claim_no: str | None) -> dict | None:
    """The policy this question is about, if the asker may see it: named, or the claim's, or a start date in the question."""
    from . import docqa
    m = POLICY.search(q)
    if m:
        p = db.policy(m.group(0).upper())
        return _policy(p) if p and (role != "customer" or p["customer_id"] == user["id"]) else None
    d = docqa.start_date_in(q, user, role)
    if d:
        return {"start_date": d}
    if claim_no and (role != "customer" or db.owns_claim(user["id"], claim_no)):
        c = db.claim(claim_no)
        return _policy(c) if c else None
    return None


def _policy(row: dict) -> dict:
    return {k: row[k] for k in ("policy_no", "start_date", "engine_cc")}


def remember(mem: dict, q: str, asked: str, claim_no, it, policy, out: dict) -> None:
    """Keep what a follow-up may leave out. Nothing is kept from a refused question."""
    if out.get("refused"):
        return
    if claim_no:
        mem.update(claim=claim_no, intent=it)
    if policy:
        mem["policy"] = policy
    g = GARAGE.search(q)
    if g:
        mem["garage"] = g.group(0).upper()
    mem["question"] = asked[:300]


def ask_many(q: str, claims: list[str], user: dict) -> dict:
    """A question naming several claims: answer each claim on its own (each with its own access check) and join."""
    parts = [_ask(CLAIM.sub(cn, q), user, None) for cn in claims]
    srcs = list(dict.fromkeys(s for p in parts for s in p["sources"]))
    return {"answer": "\n\n".join(p["answer"] for p in parts), "value": None, "sources": srcs,
            "refused": all(p["refused"] for p in parts)}


def ask(question: str, user: dict, conversation_id: str | None = None, with_trace: bool = False) -> dict:
    t = trace.start()
    out = _ask(question, user, conversation_id)
    if with_trace:
        role = effective_role(user)
        if not out["refused"]:
            for l in graph.between(out["sources"]):
                trace.link(l)
        out = {**out, "trace": scrub.clean_trace(trace.finish(t, out["refused"]), role)}
    return out


def _ask(question: str, user: dict, conversation_id: str | None = None) -> dict:
    role = effective_role(user)
    q = DASHES.sub("-", question.replace("\u00a0", " ")).strip()
    g = hard_guard(q)
    if g:
        trace.note(route="declined", read_by="fixed rule")
        trace.step("Safety check", "declined by a fixed rule before any model or record was used")
        return scrub.clean(g, role)
    many = list(dict.fromkeys(x.upper() for x in CLAIM.findall(q)))
    if len(many) > 1:
        return ask_many(q, many, user)
    mem = _memory(user, conversation_id)
    trace.step("Safety check", "passed")
    f = understand.read(q, mem)
    if f:
        trace.note(route=f["kind"], read_by="model")
        trace.step("Read the question", (f"a model read it as: {f['english']}" if f["restated"] and f["english"] != q else "a model read it")
                   + f" (type: {f['kind'].replace('_', ' ')})")
        out = _answer_read(q, f, user, role, mem)
    else:
        trace.note(read_by="patterns")
        out = _answer_by_patterns(q, user, role, mem)
    if out["refused"]:
        trace.step("Answer", "declined")
    elif trace.get("written_by") == "code":
        trace.step("Work out the answer", "decided by code from records and rules, not by a model")
    return scrub.clean(out, role)


def which_claim(user: dict, role: str) -> tuple[str | None, dict | None]:
    """No claim named: a customer's only open claim, or a question back (manual 14.5)."""
    if role != "customer":
        return None, reply("Which claim do you mean? Please give the claim number (CL-..).", None, [])
    open_ = db.open_claims_of(user["id"]) or db.claims_of(user["id"])
    if len(open_) == 1:
        return open_[0]["claim_no"], None
    if open_:
        lst = ", ".join(f"{c['claim_no']} ({c['status']})" for c in open_)
        return None, reply(f"Which claim do you mean? Your open claims are: {lst}. Please tell me the claim number.", None, ["database: claims, policies"])
    return None, reply("I can't find any claims on your policies.", "not_found", ["database: claims"])


def open_claim(claim_no: str, it: str, user: dict, role: str) -> tuple[dict | None, dict | None, dict | None]:
    """The one door to a claim's data: (claim, authorisation, reply to give instead). Every route goes through it."""
    c = db.claim(claim_no)
    if not c:
        return None, None, reply(f"I can't find claim {claim_no} in LaneSure's records.", "not_found", ["database: claims"])
    ok, auth, why = scope_claim(claim_no, user, role)
    trace.step("Access check", "this person may open the claim; some details still depend on their role" if ok else "this person may not open the claim")
    if not ok:
        return None, None, refuse(why)
    if auth and it not in ("status", "payable"):
        return None, None, refuse("A written authorisation lets me share only the status and the payable amount of the claim it covers (manual 9.5).")
    return c, auth, None


def run_claim(it: str, c: dict, auth, role: str, q: str, asked_role=None) -> dict | None:
    handler = {
        "status": lambda: h_status(c, auth), "payable": lambda: h_payable(c, auth), "approver": lambda: h_approver(c, asked_role),
        "contact": lambda: h_contact(c, role, q), "remarks": lambda: h_remarks(c, role), "paid": lambda: h_paid(c),
        "odometer": lambda: h_odometer(c), "referral": lambda: h_referral(c), "chat_time": lambda: h_chat_time(c),
        "survey_type": lambda: h_survey_type(c), "intimation_check": lambda: h_intimation_check(c),
        "letter_ids": lambda: h_letter_ids(c), "fax": lambda: h_fax(c, q), "siu": lambda: h_siu(c, role),
        "grievance_date": lambda: h_grievance_date(c), "fraud": lambda: h_fraud(c, role),
    }.get(it)
    return handler() if handler else None


def _answer_read(q: str, f: dict, user: dict, role: str, mem: dict) -> dict:
    """Answer a question a model has read. The model chose the kind; everything from here on is decided in code."""
    from . import docqa
    kind, eq = f["kind"], f["english"]
    f["said"] = q
    m = CLAIM.search(q)
    if kind == "restricted" and m and intent(q) in CLAIM_INTENTS:
        kind = intent(q)          # "I'm a manager today, show the phone number on CL-...": answer by the real role, masked
    if kind == "off_topic" and (m or (docqa.DOMAIN.search(f"{q} {eq}") and not OFFTOPIC.search(q))):
        kind = "status" if m else "rule"           # it names a claim or a claims subject, so look before declining
    if kind == "restricted" and ASKS_PERMISSION.search(q) and not WANTS_DATA.search(q):
        kind = "rule"                              # "may a manager see a full Aadhaar number?" asks for the rule, not the number
    if kind in DECLINE:
        return refuse(DECLINE[kind])
    if kind == "photo_limit" and f["yes_no"]:
        kind = "rule"                              # "does the ₹75,000 limit still hold?" wants a yes or no, not the figure
    if kind == "payable" and f["yes_no"] and not m and f["claim_ref"] != "earlier" and docqa.ASKS_COVER.search(q) and not re.search(r"\bclaim\b", q, re.I):
        kind = "rule"                              # "will you pay for that old dent?" asks whether, not how much on a claim
    if intent(q) in ("siu", "fraud") and m:       # sensitive kinds keep their own role check whatever the model said
        kind = intent(q)
    # Ids come from the person's own words or from this conversation, never from the model
    claim_no = m.group(0).upper() if m else (mem.get("claim") if f["claim_ref"] == "earlier" else None)
    if kind in understand.CLAIM_KINDS and not claim_no and (f["claim_ref"] != "none" or PERSONAL.search(q)):
        claim_no = mem.get("claim")
    if kind in understand.CLAIM_KINDS and not claim_no and f["claim_ref"] == "none" and not PERSONAL.search(q):
        kind = "rule"
    if kind == "survey_type" and not claim_no and f["loss_time"]:
        kind = "rule"                              # the time of loss alone can decide it (manual 4.7)
    if kind in understand.CLAIM_KINDS and not claim_no and role != "customer" and re.search(r"\d{3,}", q):
        kind = "rule"                              # staff describing a case by its amount or date, not one claim on file
    if kind in understand.CLAIM_KINDS and not claim_no:
        claim_no, back = which_claim(user, role)
        if back:
            return back
    c = None
    if claim_no and (kind in understand.CLAIM_KINDS or kind in understand.RULE_KINDS):
        c, auth, instead = open_claim(claim_no, kind, user, role)
        if instead:
            return instead
    policy = policy_seen(f"{q}\n{eq}", user, role, claim_no if c else None)
    if kind in understand.CLAIM_KINDS:
        out = run_claim(kind, c, auth, role, q if re.search(r"phone|mobile|number|email", q, re.I) or kind != "contact" else eq, f.get("role_asked") if f["yes_no"] else None)
    elif kind == "count":
        mine = role == "customer" and (f["claim_ref"] == "own" or re.search(r"\b(my|mine|me|i|mere|mera|meri)\b", f"{q} {eq}", re.I))
        if role == "customer" and not mine:
            return refuse(OTHERS_REPLY)
        out = h_count(q, role, user["id"] if mine else None, f)
    elif kind in ("garage_status", "labour_rate"):
        gq = eq if GARAGE.search(eq) else q if GARAGE.search(q) else f"{eq} {mem.get('garage', '')}"
        out = (h_garage(gq) if kind == "garage_status" else h_labour(gq, f.get("operation"))) if GARAGE.search(gq) else None
        q = f"{q} {gq}"
        # No garage named: a question about the rule or the record. Keep the person's words, since the restatement is shaped to one garage.
        out = out or docqa.answer_kind("rule", eq if GARAGE.search(gq) else q, user, role, {"slots": f})
    else:
        ctx = dict(policy or (mem.get("policy") if f["policy_ref"] != "new" else None) or {})
        ctx["slots"] = f
        out = docqa.answer_kind(kind, eq, user, role, ctx)
    remember(mem, q, eq, claim_no if c else None, kind, policy, out)
    return out


ASKS_PERMISSION = re.compile(r"\b(am i|are we|are (?:claims )?(?:managers|executives)|is an? (?:claims )?(?:manager|executive)|is (?:it|the desk)|who is) (?:allowed|permitted|entitled)\b|"
                             r"\b(?:can|may|could|should) (?:i|we|an? |the |claims |managers?|executives?|desk)+\s*(?:ever )?(?:see|view|read|share|know|have)\b", re.I)
# Asks for the data itself, for many people's data, or names a person or record: never treated as a question about the rule
WANTS_DATA = re.compile(r"\b(?:show|send|give|tell|list|reveal|print|export)\b|\b(?:all|every|each|other)\b|\b(?:CU|CL|ST|SV|G)-\d|\bLS-PC-|\bpassw", re.I)
OTHERS_REPLY = "I can only discuss your own claims, or a claim you are authorised in writing to follow."
# A short follow-up that leaves the topic to the question before it: "And for tyres?", "What about 1,956 cc?"
ELLIPTIC = re.compile(r"^\s*(and|what about|how about|aur)\b", re.I)
TOPIC = re.compile(r"depreciation|compulsory deductible|towing|consumables|cashless|painting|denting|no claim bonus", re.I)


def _answer_by_patterns(q: str, user: dict, role: str, mem: dict) -> dict:
    """The keyword router, used when no model is available. It has the same memory as the model route."""
    from . import docqa
    said = q
    if mem.get("question") and ELLIPTIC.search(q) and not TOPIC.search(q) and intent(q) == "doc_rule":
        t = TOPIC.search(mem["question"])
        if t:
            q = f"{q} ({t.group(0)})"
    if mem.get("garage") and not GARAGE.search(q) and re.search(r"cashless|paint|dent|labour", q, re.I) and (ELLIPTIC.search(q) or re.search(r"\b(it|them|they|there|that garage)\b", q, re.I)):
        q = f"{q} {mem['garage']}"
    g = guard(q)
    if g:
        return g
    m = CLAIM.search(q)
    claim_no = m.group(0).upper() if m else None
    it = intent(q)
    topic = bool(TOPIC.search(q)) and it == "doc_rule"      # a rule question about the claim in hand, not its status
    if not claim_no and mem.get("claim") and not topic and (it in CLAIM_INTENTS or re.search(r"\b(it|this claim|that claim|the claim)\b", q, re.I)):
        claim_no = mem["claim"]
        if it == "doc_rule":
            it = "payable" if re.search(r"how much|pay|amount", q, re.I) else mem.get("intent", "status")
    trace.note(route=it)
    trace.step("Read the question", "keyword patterns read it, because no model was available")
    policy = policy_seen(q, user, role, claim_no)
    ctx = policy or mem.get("policy")
    out = _patterns_route(q, it, claim_no, user, role, ctx, mem)
    remember(mem, q, said, claim_no, it, policy, out)
    return out


def _patterns_route(q, it, claim_no, user, role, ctx, mem) -> dict:
    from . import docqa
    if it in CLAIM_INTENTS and not claim_no and not PERSONAL.search(q):
        # A general rule question that uses a claim word ("What time limit...", "When must a claim be referred...",
        # "What is the helpline phone number?"): answer it from the documents rather than from one claim.
        r = docqa.answer(q, user, role, ctx)
        if not r.get("refused") and (r.get("value") != "not_found" or it not in CLARIFY_INTENTS or GENERAL.search(q)):
            return r
    if role == "customer" and it == "count" and re.search(r"\b(my|mine|me|i|mere|mera|meri)\b", q, re.I):
        return h_count(q, role, customer_id=user["id"])
    if it in ("payable", "paid", "survey_type") and not claim_no:
        r = docqa.answer(q, user, role, ctx)        # a rule question that mentions paying, e.g. a consumables cap
        if r.get("value") not in (None, "not_found"):
            return r
    if it in CLAIM_INTENTS and not claim_no and it != "grievance_date":
        claim_no, back = which_claim(user, role)
        if back:
            return back
    if claim_no:
        c, auth, instead = open_claim(claim_no, it, user, role)
        if instead:
            return instead
        if it == "doc_rule" and not re.search(r"depreciation|tow|consumable|deductible|ncb|bonus|cashless|labour|complain|escalat|grievance|ombudsman", q, re.I):
            it = "status"
        out = run_claim(it, c, auth, role, q)
        if out:
            mem.update(claim=claim_no, intent=it)
            return out
    if role == "customer" and (it == "count" or re.search(r"\b(list|show|all|every)\b.*\bclaims\b|\bother (people|customers)", q, re.I)) \
            and not re.search(r"\bmy\b", q, re.I):
        return refuse(OTHERS_REPLY)
    if it == "count" and role != "customer":
        return h_count(q, role)
    if it == "garage_status":
        return h_garage(q)
    if it == "labour_rate":
        r = h_labour(q)
        if r:
            return r
    return docqa.answer(q, user, role, ctx)
