# Payout rules audit

Every rule in the documents that changes the payable amount, or how it is paid, against the calculator (`app/rag/calc.py`).
Tests: `python tools/calc_test.py` (48 checks, one or more edge cases per rule, plus all 815 approved or settled claims in the database reproduced to the rupee).

| # | Rule | Source | In code | Edge cases tested | Result |
|---|---|---|---|---|---|
| 1 | Wording chosen by the policy **start** date, not the loss date | Each wording's clause A1/A2; circulars 2026/02, 2026/31; bulletins | `rules.wording_for(start_date)` | 30 Sep → v3, 1 Oct → v4, 14 Dec → v4, 15 Dec → v5, 2025 start → v3, all with a 16 Dec loss | Pass |
| 2 | Metal depreciation by car age (completed months, registration to loss) | Clause B5, Schedule A bands | `months_between`, `rules.metal_rate` | exactly 6 months 0%, 7 months 5%, 13 months 10%, 120 months 40%, 121 months 50% | Pass |
| 3 | Plastic/rubber/nylon 50% (v3), 40% (v4, v5); fibreglass 30%; glass nil; tyres, tubes, batteries 50% | Schedule A of each version | `rules.group_rate` per version | each group, each version | Pass |
| 4 | New rates for policies starting on or after 1 Jan 2027 (plastic 35%, fibreglass 25%) | Rate card addendum RC-2027-01 | `rules.addendum()` in `calc.payable` (**added today**) | 2027 policy: plastic 35%, fibreglass 25%; 2026 policies unchanged | Pass |
| 5 | Labour never depreciated | Clause C3 | labour summed as is | part + labour | Pass |
| 6 | Compulsory deductible by engine cc, per version; voluntary deductible after it | Schedule B, clauses C5, C6 | `w.deductible`, `voluntary_deductible` | 1,500 cc vs 1,501 cc, v3 vs v4 amounts, voluntary on top | Pass |
| 7 | Nil Depreciation removes depreciation but not on tyres, tubes, batteries | Add-on N1, N2; bulletins | `exempt = zd and mat not in (tyre, tube, battery)` | plastic 0% and tyre 50% on the same claim | Pass |
| 8 | Nil Depreciation for the first 2 claims of the policy year, by intimation order, rejected claims not counted | Add-on N3 | `nil_dep_applies` | claim 1 covered, claim 3 not, claim 3 with an earlier rejection covered | Pass |
| 9 | Deductibles still apply with add-ons | Add-on N5, P2 | always deducted | ZD claim with voluntary deductible | Pass |
| 10 | Constructive total loss above 75% of IDV (parts + consumables + labour before depreciation): pay IDV less both deductibles | Clause C7 | total-loss branch | exactly 75% → repair; 75.01% → total loss; consumables and labour pushing it over | Pass |
| 11 | Consumables only with the CON add-on; in full under v3/v4; capped at ₹5,000 under v5 | Clauses C4, C4A; add-on K1, K2 | consumables branch | no add-on, v4 in full, v5 cap | Pass |
| 12 | Water damage to the engine excluded unless Engine Protect | Clause E4; add-on P1, P2 | `flood_engine` + `EP` | without EP excluded, with EP paid less depreciation | Pass |
| 13 | Rounded to the nearest rupee, never below zero | Clause C8 | `max(round(...), 0)` | claim below deductible → 0; .5 rounding | Pass |
| 14 | Rejected claim pays nothing | Database status, exceptions E1-E6 | `Result.rejected` (**added today**: before, a rejected claim showed the formula amount) | rejected status | Pass |
| 15 | Garage suspended from the cashless network: settled as reimbursement; amount unchanged | Clause F4; weekly bulletins (suspensions, returns, corrections) | `_notes` in calc (**added today**) | G-114 after its 12 Nov suspension flagged; before it not | Pass |
| 16 | Temporary relief circulars (e.g. 30 days to report West-3 rainfall losses, 20-30 Nov 2026) change **on-time intimation only**; a late intimation never changes the amount | Circulars 2026/41, 2025/17 (lapsed), 2026/20; clause F1 | `h_intimation_check` (date window, cities, cause); amount untouched | Scenario D8; lapsed 2025 circular still covers losses inside its own window, as its paragraph 3 says | Pass |
| 17 | Approval authority by payable amount; total loss → Head of Claims; circular 44 changes West-3 flood limits | SOP 5; manual 8.2, 8.3; circular 2026/44 | `calc.approver` | total loss, ordinary ₹54,400, West-3 flood ₹1,09,200 | Pass |
| 18 | PAN and address proof before paying above ₹1,00,000 | Circular 2025/04 | `_notes` (**added today**) | ₹1,08,500 claim gets the note | Pass |
| 19 | Withdrawn or superseded circulars never apply (e.g. 2026/33 photo limit withdrawn by 2026/36; archive) | Manual 2.x; circulars 2026/36, 2026/43 | status filter in ingest (`withdrawn`, `archive`) | Scenario F7 | Pass |
| 20 | Towing reimbursement limits | Manual 7.3, Annexure C endorsements | rule lookup (towing is not in claim items) | Scenarios F1, F6 | Pass |

Not in the payable amount, by design: Nil Depreciation sold on a car older than 5 years (N4) is a sales error, so we warn and still apply the add-on as sold.
