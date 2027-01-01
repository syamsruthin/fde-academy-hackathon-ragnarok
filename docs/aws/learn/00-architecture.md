# Lesson 0: architecture and trade-offs

**After this lesson you can** draw the system from memory, follow one question through it, and defend each main choice against an alternative.

![Architecture](../architecture.svg)

## 1. Why: what changes between a demo and production

The hackathon version answers well, but it has four gaps. Each gap explains a piece of the AWS design.

| Gap in the demo | What goes wrong | What fixes it |
|---|---|---|
| The app believes the id and role in the request | Anyone can claim to be a manager | Cognito proves who you are, and the server looks up what you may do |
| Conversations live in the server's own memory | A restart loses them, and a second server cannot see them | DynamoDB holds them outside the server |
| Every push to `main` goes straight to users | A bad change reaches everyone | Staging, tests, an approval, and a way back |
| Nobody is told when it breaks or costs too much | You find out from users or the bill | Logs, alarms, budgets and daily limits |

**The main idea:** a server in production must be replaceable. If any copy can vanish at any moment without losing anything, you can scale it, update it and recover it. That is what "stateless" means, and it is why memory moves to a database.

## 2. Build: follow one question

Someone asks: *"How much will you pay on my claim, and why was the tyre cut by half?"*

| Step | Where | What happens | If it fails |
|---|---|---|---|
| 1 | Cognito | Checks the password and gives the browser a signed token | No token, no access |
| 2 | CloudFront | Receives the request on one https address and passes it on | The person sees an error page |
| 3 | API Gateway | Checks the token's signature and expiry | Refused here, before any cost |
| 4 | Lambda | Looks up the person's real id and role in DynamoDB, then the daily limit | Unknown person or limit reached: a clear message |
| 5 | Lambda | Loads the conversation's working memory | The question is treated as a new conversation |
| 6 | OpenRouter | A small model decides what is being asked | Nova, then keyword rules |
| 7 | Lambda | **Code** reads the claim and works out the amount | Says it could not work it out, and never guesses |
| 8 | Lambda and OpenRouter | Finds the tyre rule and writes the explanation | Nova writes it, or the passage is shown |
| 9 | Bedrock | Nova checks the written answer against the passages | Answer goes out marked "not checked" |
| 10 | Lambda and DynamoDB | Masks personal details, saves the turn and replies | The answer is still sent, and the failed save is logged |

Steps 1 to 10 are the target design. In today's code, steps 6 to 8 and the masking already exist. They are in `app/rag/understand.py`, `calc.py`, `docqa.py` and `scrub.py`.

### Two patterns worth naming

**Models for language, code for decisions.** The model reads and explains. Code decides money, access and approval limits, because those must come out the same every time and must be testable.

**Agentic RAG.** Plain RAG is one straight line: search, then answer. It becomes agentic when something looks at the result and chooses the next step. Here the checker chooses between *accept*, *rewrite* and *search again*. It gets one retry and 25 seconds, because a loop without a limit is a cost and reliability problem.

## 3. The trade-offs

**Serverless or containers?** Lambda costs nothing while idle and suits a few questions a day. Its price is a slower first request and a 30-second limit at API Gateway. We would move to containers if traffic were constant all day or requests ran for minutes.

**Why no vector database?** 753 passages with 3,072 numbers each take about 9 MB as 32-bit numbers. Comparing a question with all of them is one fast matrix multiplication. A vector database earns its cost with far more passages, frequent updates, or several apps sharing one index.

**Why DynamoDB for memory but SQL for claims?** Memory is always read the same way: "this person's conversation". A key lookup fits that, and expiry is built in. Claims are joined, counted and filtered in many ways, which is what SQL is for. Choose the database by how the data is read.

**Why two model providers?** This account cannot use Claude on Bedrock. That limit gave us two advantages: a backup when one provider fails, and a checker that is not marking its own work. The cost is a second bill and a second way to fail.

**Why keep only a little memory for the model?** Sending the whole history costs more on every turn, distracts the model, and carries any planted instruction forward. We send the claim, policy, garage and last question.

## 4. See it

Nothing is in AWS yet, so look at the code this design starts from:

- `app/app.py`: the `User` class shows the id and role being taken from the request.
- `app/rag/pipeline.py`: `MEMORY` is a plain dictionary. That one line is why a restart loses conversations.
- `app/rag/pipeline.py`: `open_claim` is the single door to a claim's data. It stays as it is on AWS.

## 5. Break it

This uses the hackathon version on your own computer and needs no model key.

1. Run `pip install -r requirements.txt`, then `python app/app.py`, and open `http://localhost:8000`.
2. Sign in as the customer `CU-10006` and ask: *What is the status of CL-26-0002846?*
3. Ask the follow-up: *And how much is payable on it?* It answers ₹24,300, because it remembers the claim.
4. Stop the server, start it again, and ask the same follow-up in the same page.
5. Now it replies *"I can't find any claims on your policies."* It has forgotten the claim. Phase 2 repeats this on AWS, where it should remember.

## 6. Explain it back

Answer from memory, in two or three sentences each, before opening the hints.

1. Your assistant gives a customer another customer's claim status. Which parts of this design should have stopped it, in order?
2. Traffic grows from 50 questions a day to 50 a second. What breaks first, and what do you change?
3. Someone says: "Just let the model calculate the payout, it is good at maths now." What do you answer?

<details>
<summary>Hints</summary>

1. Start at the token, then the role lookup, then the ownership check in `open_claim`. Mention that the model never decides access.
2. Look at the limit of 10 requests at once, then the model provider's rate limits and the cost per question. The database is not first.
3. Think about repeatability, testing (815 of 815 past payouts match today), audit, and who is accountable for a wrong payment.

</details>

## Words to know

| Word | Meaning |
|---|---|
| Stateless | The server keeps nothing it cannot lose |
| Authentication | Proving who you are |
| Authorisation | Deciding what you may do |
| Cold start | The extra wait when Lambda starts a new copy |
| Grounding | Keeping an answer tied to the passages it came from |
| Infrastructure as code | The whole set-up described in a file, so it can be rebuilt |
