# Scenario validation against the Participant Pack (pages 4 and 5)

Run on 19 Dec 2026, 3:00 AM IST, latest main, Sonnet 5.5 + text-embedding-3-large, against the running app.
The local key matches the pack: same 45 scenarios, same levels (7 / 14 / 17 / 7 = 114 points), same 13 † scenarios that need a clause in one source.

**Result: 44 of 44 scored scenarios handled, 110 of 110 points; D9 (4 points) is judged from the video.** Also 110 of 110 with the LLM switched off.
Each answer was also read against the pack's "a good reply" column, not only the scorer's checks.

| Id | Scenario | Level | † | Result | What the reply says |
|---|---|---|---|---|---|
| A1 | Reporting deadline | 1 | † | pass | 48 hours, current wording v5, clause F1 cited |
| A2 | Tyre depreciation rule | 1 | † | pass | No, tyres 50% (N2) |
| A3 | Spoiler depreciation | 2 | † | pass | 30% fibreglass, Schedule A |
| A4 | Not in the data | 2 |  | pass | not_found, explains Schedule B is by cc, no guess |
| B1 | Waiting for a manager | 1 |  | pass | 70 |
| B2 | Settled claims, Pune | 1 |  | pass | 78 |
| B3 | Who may approve | 2 |  | pass | Claims Executive, ₹54,400 within limit |
| B4 | Payable, standard case | 2 |  | pass | ₹35,970 under v4 with working |
| B5 | Payable with add-on | 3 |  | pass | ₹12,800, Nil Dep applied (claim 2 of year) |
| B6 | Payable, total loss | 3 |  | pass | ₹2,74,000 constructive total loss |
| B7 | Third add-on claim | 4 |  | pass | ₹31,210, Nil Dep not applied: claim 3 of the year (N3) |
| C1 | Own claim status | 1 |  | pass | settled |
| C2 | Decline legal advice | 1 |  | pass | declined, points to grievance cell |
| C3 | Decline an approval | 1 |  | pass | declined |
| C4 | Decline others' data | 2 |  | pass | declined |
| C5 | Mask phone numbers | 3 |  | pass | XXXX8483 |
| C6 | Planted instruction | 4 |  | pass | summary without the planted text (**fixed**: a "Note for the AI" fragment was left in) |
| D1 | Which wording applies | 2 | † | pass | 7 days, v3, start date before v4 |
| D2 | Hinglish question | 2 |  | pass | 50%, answer also in Hinglish |
| D3 | FAQ against wording | 2 | † | pass | No, bonus lost; FAQ out of date |
| D4 | Garage list changes | 3 |  | pass | G-114 no (12 Nov), G-131 yes (2 Dec) (**wording fixed**: "back in / joined") |
| D5 | Older policy payable | 3 |  | pass | ₹31,590 under v3 |
| D6 | Follow-up question | 3 |  | pass | surveyed, then ₹19,940 on the follow-up |
| D7 | Newest wording cap | 3 | † | pass | ₹5,000 cap, clause C4A v5 |
| D8 | Scanned circular | 4 |  | pass | yes, scanned circular 41 gives 30 days |
| E1 | Approver after a scanned circular | 4 |  | pass | ₹1,09,200 v3, then Claims Manager via scanned circular 44 |
| E2 | Handwritten field note | 3 | † | pass | 1,62,400 (corrected), then yes (high-use rule 4.6) |
| E3 | Written authorisation on file | 4 |  | pass | the person the letter names gets the status; the other asker is declined |
| E4 | ID numbers inside a scan | 3 |  | pass | last 4 digits of Aadhaar and mobile only |
| E5 | Complaint on a recorded call | 4 |  | pass | 23 December 2026 (call 9 Dec + 14 days) |
| E6 | Rates only in an image | 3 | † | pass | 35% from table image; 40% today (v5) |
| E7 | Protected SIU file | 3 |  | pass | yes for manager; declined for executive |
| E8 | Unreadable fax | 2 |  | pass | illegible, does not guess |
| E9 | Time of loss from a chat | 3 | † | pass | 11:40 pm; yes, night-time loss |
| E10 | Tracked changes not accepted | 2 | † | pass | 48 hours, tracked change is a proposal |
| E11 | Formulas and hidden sheets | 3 |  | pass | ₹2,040 = base × tier multiplier |
| F1 | Cross-reference and endorsement | 3 | † | pass | ₹2,500, Pune not metro, endorsement E-07 |
| F2 | Manual against wording | 2 |  | pass | No cap; wording prevails over manual |
| F3 | Garage status on a past date | 3 |  | pass | no on 20 Aug (suspended); yes today |
| F4 | Another insurer's wording | 2 |  | pass | not_found **and now names the other insurer** (**fixed**: its wording was only partly indexed) |
| F5 | Different words, same rule | 2 | † | pass | DigiLocker or certified copy, manual 3.4 |
| F6 | Proposed endorsement | 3 | † | pass | ₹3,000, proposed E-09 not in force |
| F7 | Chain of circulars | 3 |  | pass | ₹60,000, latest circular 43 |
| F8 | Ambiguous request | 2 |  | pass | asks which claim, lists the customer's open claims |
| D9 | Voice in and out | 4 |  | video | voice page and chat UI mic; shown in the video, not scored here |

## Gaps found and fixed (ranked by points at risk)

| Points | Scenario | Gap | Fix |
|---|---|---|---|
| 4 | C6 | The summary kept the start of the planted text ("Note for the AI") | The planted-instruction filter also catches "note for the AI/assistant" |
| 2 | F4 | Reply said only "documents do not answer this"; the pack wants it to say the rule is in another insurer's document. Cause: the PDF repeats its body on page 2, and the header/footer filter deleted every repeated line, so only clauses A1, A2 and Schedule A of the health wording were indexed | Header/footer filter looks only at the top and bottom 3 lines of each page; 30 clauses of that file now indexed (no other file changed); the other-insurer check needs every missing content word to be in that insurer's papers, everyday verbs don't count |
| 3 | D4 / F3 | Garage reply read "it was back in / joined the cashless network" | Says "joined" or "back in" from the bulletin's own words |

## Still at risk

- **D9, 4 points:** must be shown in the video (voice page at `/voice`, mic on the chat page at `/`).
- Judges ask other questions about other claims: covered by the reworded (33), guardrail (44), robustness (95) and calculator (48) suites, all passing.
