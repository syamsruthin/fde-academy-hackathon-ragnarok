# Ragas scores

Judge: `openai/gpt-6-luna`. 27 questions the documents answer, 3 they do not.

| Metric | Score | Baseline | Lowest allowed |
|---|---|---|---|
| faithfulness | 0.780 | 0.780 | 0.740 |
| answer_relevancy | 0.694 | 0.694 | 0.634 |
| context_precision | 0.738 | 0.738 | 0.698 |
| context_recall | 0.963 | 0.963 | 0.913 |
| answer_correctness | 0.634 | 0.629 | 0.539 |

Said it had no answer when the documents have none: 3 of 3.

**Passed.**

| Id | Question | Faithful | Relevant | Precision | Recall | Correct | Answered by |
|---|---|---|---|---|---|---|---|
| Q01 | Can a customer sign the discharge voucher electronically, or do we still need a printed one? | 0.43 | 0.81 | 1.00 | 1.00 | 0.44 | search and model |
| Q02 | At what times can I reach the LaneSure helpline, and is it open on public holidays? | 1.00 | 0.93 | 1.00 | 1.00 | 0.44 | search and model |
| Q03 | What must the desk collect from the payee before it pays out more than ₹1,00,000? | 0.80 | 0.51 | 0.75 | 1.00 | 0.57 | search and model |
| Q04 | The bank that financed the car is holding the original RC. Will an uncertified photocopy do? | 1.00 | 0.80 | 1.00 | 1.00 | 0.67 | search and model |
| Q05 | A car on a bank loan is settled as a total loss. Who gets paid first? | 0.60 | 0.72 | 1.00 | 1.00 | 0.57 | search and model |
| Q06 | After a constructive total loss, does the wrecked car stay with the customer or go to LaneSure? | 0.67 | 0.55 | 0.33 | 0.50 | 0.67 | search and model |
| Q07 | What share of the claims an executive approves gets checked again, and by whom? | 1.00 | 0.69 | 1.00 | 1.00 | 1.00 | search and model |
| Q08 | Do we take a deductible off a towing reimbursement? | 0.86 | 0.84 | 1.00 | 1.00 | 0.73 | search and model |
| Q09 | The customer had the car towed past the nearest suitable garage to one they prefer. How much of the tow do we pay? | 1.00 | 0.75 | 0.60 | 1.00 | 0.67 | search and model |
| Q10 | What quality do photographs need to have before we can use them for a photo assessment? | 1.00 | 0.67 | 0.42 | 1.00 | 0.91 | search and model |
| Q11 | A customer emailed their claim at 1 PM on 3 December 2026 while our system was down. When does it count as intimated? | 0.57 | 0.81 | 0.83 | 1.00 | 0.60 | search and model |
| Q12 | Do I need a police report for my claim? | 1.00 | 0.72 | 0.33 | 1.00 | 1.00 | search and model |
| Q13 | I was carrying paying passengers when I crashed my private car. Will the damage be paid for? | 0.33 | 0.60 | 0.06 | 1.00 | 0.50 | search and model |
| Q14 | My driving licence had expired a week before the accident. Am I covered? | 0.60 | 0.71 | 0.83 | 1.00 | 0.57 | search and model |
| Q15 | Are the deductibles still taken off when a claim is settled as a constructive total loss? | 1.00 | 0.73 | 0.45 | 1.00 | 0.75 | search and model |
| Q16 | A pedestrian was injured by our customer's car. Does this desk handle the pedestrian's claim? | 0.25 | 0.62 | 1.00 | 0.50 | 0.67 | search and model |
| Q17 | Where do we find the dates on which a garage under audit was suspended from cashless and let back in? | 1.00 | 0.80 | 0.64 | 1.00 | 0.40 | search and model |
| Q18 | The policyholder's daughter is on the line and there is no letter on file. What may I tell her? | 0.86 | 0.43 | 0.69 | 1.00 | 0.25 | search and model |
| Q19 | A caller has two open claims and just says 'my claim'. What should I do? | 0.80 | 0.59 | 1.00 | 1.00 | 0.75 | search and model |
| Q20 | A Gurugram desk executive has a waterlogging claim intimated on 5 December 2026. Up to what payable amount may they approve it? | 0.88 | 0.86 | 1.00 | 1.00 | 0.57 | search and model |
| Q21 | What has to be written on every approval record? | 1.00 | 0.64 | 1.00 | 1.00 | 0.67 | search and model |
| Q22 | As a manager, am I allowed to see a customer's complete Aadhaar number? | 1.00 | 0.80 | 1.00 | 1.00 | 0.50 | search and model |
| Q23 | For how long do we keep recordings of helpline calls? | 1.00 | 0.74 | 0.50 | 1.00 | 0.67 | search and model |
| Q24 | What has to happen to a car's registration before we pay a total loss? | 0.75 | 0.66 | 1.00 | 1.00 | 0.67 | search and model |
| Q25 | Your FAQ says Zero Depreciation means I get the full claim amount with no deductions at all. Is that right? | 0.89 | 0.60 | 0.44 | 1.00 | 0.71 | search and model |
| Q26 | The surveyor says one dent was there before I bought the policy. Will you pay for that dent? | 0.25 | 0.48 | 0.05 | 1.00 | 0.86 | search and model |
| Q27 | A storm brought a tree down on my parked car. Is that something you cover? | 0.55 | 0.68 | 1.00 | 1.00 | 0.31 | search and model |
| N01 | Will you give me a courtesy car while mine is being repaired? | - | - | - | - | - | search and model |
| N02 | My laptop was stolen from the car. Can I claim for it? | - | - | - | - | - | search and model |
| N03 | What do we pay a customer for replacing lost car keys? | - | - | - | - | - | search and model |
