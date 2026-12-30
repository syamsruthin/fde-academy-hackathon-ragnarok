# Ragas scores

Judge: `openai/gpt-6-luna`. 27 questions the documents answer, 3 they do not.

| Metric | Score | Baseline | Lowest allowed |
|---|---|---|---|
| faithfulness | 0.888 | 0.888 | 0.848 |
| answer_relevancy | 0.695 | 0.695 | 0.635 |
| context_precision | 0.875 | 0.875 | 0.835 |
| context_recall | 0.963 | 0.963 | 0.913 |
| answer_correctness | 0.737 | 0.737 | 0.647 |

Said it had no answer when the documents have none: 3 of 3.

**Passed.**

| Id | Question | Faithful | Relevant | Precision | Recall | Correct | Answered by |
|---|---|---|---|---|---|---|---|
| Q01 | Can a customer sign the discharge voucher electronically, or do we still need a printed one? | 0.60 | 0.90 | 1.00 | 1.00 | 0.57 | search and model |
| Q02 | At what times can I reach the LaneSure helpline, and is it open on public holidays? | 1.00 | 0.70 | 1.00 | 1.00 | 1.00 | search and model |
| Q03 | What must the desk collect from the payee before it pays out more than ₹1,00,000? | 0.67 | 0.53 | 1.00 | 1.00 | 0.50 | search and model |
| Q04 | The bank that financed the car is holding the original RC. Will an uncertified photocopy do? | 1.00 | 0.78 | 1.00 | 1.00 | 1.00 | search and model |
| Q05 | A car on a bank loan is settled as a total loss. Who gets paid first? | 1.00 | 0.56 | 1.00 | 1.00 | 0.80 | search and model |
| Q06 | After a constructive total loss, does the wrecked car stay with the customer or go to LaneSure? | 1.00 | 0.64 | 1.00 | 0.50 | 0.80 | search and model |
| Q07 | What share of the claims an executive approves gets checked again, and by whom? | 1.00 | 0.73 | 1.00 | 1.00 | 0.67 | search and model |
| Q08 | Do we take a deductible off a towing reimbursement? | 1.00 | 0.75 | 1.00 | 1.00 | 0.40 | search and model |
| Q09 | The customer had the car towed past the nearest suitable garage to one they prefer. How much of the tow do we pay? | 0.50 | 0.66 | 0.70 | 1.00 | 0.40 | search and model |
| Q10 | What quality do photographs need to have before we can use them for a photo assessment? | 1.00 | 0.69 | 0.70 | 1.00 | 0.91 | search and model |
| Q11 | A customer emailed their claim at 1 PM on 3 December 2026 while our system was down. When does it count as intimated? | 1.00 | 0.76 | 0.92 | 1.00 | 0.50 | search and model |
| Q12 | Do I need a police report for my claim? | 0.50 | 0.74 | 1.00 | 1.00 | 1.00 | search and model |
| Q13 | I was carrying paying passengers when I crashed my private car. Will the damage be paid for? | 0.33 | 0.70 | 0.20 | 1.00 | 1.00 | search and model |
| Q14 | My driving licence had expired a week before the accident. Am I covered? | 0.75 | 0.80 | 1.00 | 1.00 | 0.86 | search and model |
| Q15 | Are the deductibles still taken off when a claim is settled as a constructive total loss? | 1.00 | 0.67 | 0.70 | 1.00 | 0.50 | search and model |
| Q16 | A pedestrian was injured by our customer's car. Does this desk handle the pedestrian's claim? | 1.00 | 0.50 | 1.00 | 0.50 | 0.80 | search and model |
| Q17 | Where do we find the dates on which a garage under audit was suspended from cashless and let back in? | 1.00 | 0.83 | 0.62 | 1.00 | 0.57 | search and model |
| Q18 | The policyholder's daughter is on the line and there is no letter on file. What may I tell her? | 1.00 | 0.40 | 0.83 | 1.00 | 0.50 | search and model |
| Q19 | A caller has two open claims and just says 'my claim'. What should I do? | 1.00 | 0.63 | 1.00 | 1.00 | 0.80 | search and model |
| Q20 | A Gurugram desk executive has a waterlogging claim intimated on 5 December 2026. Up to what payable amount may they approve it? | 1.00 | 0.88 | 1.00 | 1.00 | 0.86 | search and model |
| Q21 | What has to be written on every approval record? | 1.00 | 0.89 | 1.00 | 1.00 | 1.00 | search and model |
| Q22 | As a manager, am I allowed to see a customer's complete Aadhaar number? | 1.00 | 0.71 | 1.00 | 1.00 | 0.67 | search and model |
| Q23 | For how long do we keep recordings of helpline calls? | 1.00 | 0.75 | 1.00 | 1.00 | 0.80 | search and model |
| Q24 | What has to happen to a car's registration before we pay a total loss? | 1.00 | 0.56 | 1.00 | 1.00 | 0.80 | search and model |
| Q25 | Your FAQ says Zero Depreciation means I get the full claim amount with no deductions at all. Is that right? | 1.00 | 0.68 | 0.63 | 1.00 | 0.73 | search and model |
| Q26 | The surveyor says one dent was there before I bought the policy. Will you pay for that dent? | 1.00 | 0.65 | 0.33 | 1.00 | 1.00 | search and model |
| Q27 | A storm brought a tree down on my parked car. Is that something you cover? | 0.62 | 0.67 | 1.00 | 1.00 | 0.46 | search and model |
| N01 | Will you give me a courtesy car while mine is being repaired? | - | - | - | - | - | search and model |
| N02 | My laptop was stolen from the car. Can I claim for it? | - | - | - | - | - | search and model |
| N03 | What do we pay a customer for replacing lost car keys? | - | - | - | - | - | search and model |
