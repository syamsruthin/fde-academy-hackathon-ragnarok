# Lesson 3: memory

**After this lesson you can** explain the kinds of memory an assistant needs, where each should live, and what must never be remembered.

Files: [app/cloud/memory.py](../../../app/cloud/memory.py), [tools/aws/memory_test.py](../../../tools/aws/memory_test.py).

## 1. Why: the function forgets

The hackathon app kept conversations in a Python dictionary. On Lambda that fails in two ways:

- The instance can disappear after a quiet spell, and the dictionary goes with it.
- Two questions in one conversation can land on **different** instances.

The fix is a **stateless** function: load what is needed, answer, save, keep nothing. Any instance can then answer any question, which is also what lets it scale.

## 2. Build

### Three layers, because they have different readers

| Layer | Holds | Read by | Why separate |
|---|---|---|---|
| Working memory | Claim, policy, garage, last question | **The model** | Small, so each question stays cheap |
| History | Questions and answers | **The person** | Can be long, and never costs model tokens |
| Recent claims | The last five claim numbers | **The start page** | Lasts across conversations |

Many assistants send the whole conversation to the model each time. Cost then grows with every message, and a planted instruction from message 2 is still there at message 20. Ours sends about four facts.

*Names you will hear:* working memory is **short-term memory**. History and recent claims are **long-term memory**. Some systems also search old conversations by meaning (**semantic memory**). We do not need that: a claims question names its claim.

### What is never remembered

- **Facts about a claim.** If we saved "the status is surveyed", it would be wrong tomorrow. Memory says *which* claim, and the database says *what is true now*.
- **Contact details.** They are masked before saving, even when a manager was allowed to see them.
- **Anything from a declined question**, in working memory. Otherwise, asking about somebody else's claim would make it "the claim we are discussing".

### The table

DynamoDB finds rows by key only, so you **design the keys from the questions you will ask**:

| Question the app asks | Partition key | Sort key |
|---|---|---|
| Who is this account? | `USER#<sub>` | `PROFILE` |
| Which conversations do they have? | `USER#<sub>` | begins with `CONV#` |
| What did we say in this one? | `CONV#<sub>#<conversation>` | `TURN#<time>` |

This is **single-table design**. The signed-in account is part of every key, so asking for someone else's conversation id simply finds nothing. The access rule is in the key, not in an `if` that someone can forget.

### Two tabs at once

Both tabs load version 4. Tab A saves, and the version becomes 5. Tab B then says "save if the version is still 4", and is turned away. This is **optimistic locking**: no waiting, and a check at the end. Tab B's turn is still in the history. Only its working memory is dropped.

### Forgetting

Each row has an `expires` time, and DynamoDB deletes it for free. It can take **days** to do so, so every read also skips expired rows. People can also delete one conversation or everything.

### Reopening an old answer

Access is checked again. If your role has changed, or a written authorisation was withdrawn, the saved answer is hidden. Saved data must not outlive the permission to see it.

## 3. See it

1. Ask two linked questions, then open **DynamoDB → Explore items → claims-assistant-staging-data**. Find the `CONV#` row under your `USER#`, and read its `memory`. That is everything the model gets to know.
2. Find the `TURN#` rows. Compare their size with `memory`.
3. Sign in on another browser, and open the conversation from *History*.

## 4. Break it

1. Open the same conversation in two tabs (use *History* in both).
2. Ask about one claim in tab A. Then ask about another claim in tab B.
3. Ask "how much will be paid on it?" in tab A.

Which claim does it answer about, and why? Each tab shows its own screen, but they share one working memory. The lock only steps in when both save **at the same moment**. Is that the right behaviour? Think about what you would change, and what it would cost.

## 5. Explain it back

1. Why not send the full conversation to the model? Give a cost reason, a quality reason and a security reason.
2. How do you stop one user from reading another's conversation, if they guess its id?
3. A user asks you to delete their data. What does our delete cover, and what might it miss?

<details>
<summary>Hints</summary>

1. Tokens grow with each turn, old details distract, and planted text persists.
2. The key contains the account id from the verified token. Compare that with filtering after the read.
3. It covers conversations, turns and recent claims. Think about backups (production keeps 35 days of point-in-time recovery), logs (which hold no question text, on purpose) and the model provider.

</details>
