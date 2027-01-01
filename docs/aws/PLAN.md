# Claims assistant on AWS: architecture and plan

1 January 2027 · branch `main-aws` · [work log](WorkLog.md) · [decision log](DecisionLog.md) · [lessons](learn/README.md)

## Summary

Phases 0 to 4 can go live today, about five to six hours after you approve, including the lessons. They give you a production-style agentic RAG app in Mumbai, with real sign-in, saved memory, an answer-checking agent, a tested release process and alarms. The claim file reviewer follows in a later session.

The purpose is to learn production deployment with very low traffic. Every step is taught as it is built. OpenRouter is capped at $5 a month, and AWS should use under $3 a month, paid from free credits.

Nothing has been created in AWS. I only read account settings and sent about a dozen short test prompts to Bedrock to see which models work.

Four findings shape the design:

- **Claude is not available to this account on Bedrock.** Haiku 5.5, Sonnet 5.5 and Sonnet 5.6 were refused in Mumbai. Claude therefore stays on OpenRouter, where today's setup scores 110 of 110.
- **Amazon Nova works on Bedrock and is paid from the credits.** It becomes the answer checker and the backup model. You also get to run a model inside AWS.
- **The free plan ends on 1 July 2027.** The account then closes unless you upgrade it. It also closes early if the credits run out.
- **Only 10 requests can run at once, and only Mumbai works for Lambda** among the three regions I tried. Both are fine for this use.

### Choices this plan uses

| Topic | Choice |
| --- | --- |
| Purpose | Learning production deployment, very low traffic |
| Finish | Phases 0 to 4 today |
| Web address | The CloudFront address |
| Models | Claude through OpenRouter, $5 a month. Nova on Bedrock for checking and backup |
| Sign-in | Invited accounts only, one per role |
| Conversations | Kept for 30 days, with a delete button |
| Agents | Answer checker today, claim file reviewer next |
| Claims data | Read-only database file until something needs to write to it |

## Architecture

![Every question passes sign-in before it reaches the assistant](architecture.svg)

The file reviewer also calls OpenRouter. That line is left out to keep the picture readable.

### What happens to one question

1. The person signs in with Cognito, and the browser receives a token.
2. The question goes through CloudFront to API Gateway, which checks the token.
3. Lambda looks up the person's real id and role, then checks their daily limit.
4. It loads the working memory of that conversation from DynamoDB.
5. Fixed safety rules run, then a small model reads the question.
6. Code answers questions about status, payouts, approvals and access from the claims database.
7. Questions about rules go to document search, and a model writes the answer from the passages found. From phase 3, a checker compares the answer with the passages. It can ask once for a rewrite or a second search.
8. Personal details are masked. The answer is saved to the conversation and sent back with its sources.

## Services

| Service | What it does here | Why this one |
| --- | --- | --- |
| CloudFront | Gives one https address for the page and the API | No domain name needed |
| S3 | Holds the chat page in a private bucket | Only CloudFront can read it |
| Cognito | Accounts, passwords, sign-in pages | Free up to 10,000 active users a month |
| API Gateway (HTTP API) | Checks the sign-in token and limits the request rate | Rejects bad calls before any code or model runs |
| Lambda (Python) | Runs the assistant and its agents | No cost when idle. The app starts in under 1 second and uses about 90 MB in my local test |
| Bedrock (Nova 2 Lite) | Checks answers, and writes them if Claude is unreachable | Paid from AWS credits. A different model family checks Claude's work |
| DynamoDB | Conversations, recent claims, user roles, daily limits | No network setup, and it deletes expired items itself |
| Parameter Store | Holds the OpenRouter key, encrypted | The key never sits in code or in GitHub |
| CloudWatch | Logs, dashboard and alarms | Built in to Lambda |
| SNS | Sends the alarm emails | CloudWatch alarms use it directly |
| AWS Budgets | Emails you as credits are used | First safeguard on a free account |
| CloudFormation | Describes all of this in one file in the repository | The whole setup can be rebuilt or removed in one step |
| GitHub Actions | Tests and deploys (phase 4) | Uses a short-lived AWS role, so no AWS keys are stored |
| SQS | Queues claim files for review (phase 5) | A review can take longer than one web request |

### Left out on purpose

| Service | Reason | Add it when |
| --- | --- | --- |
| RDS or Aurora PostgreSQL | The smallest RDS server costs about $15 a month before storage. A private network would also need a NAT gateway, about $41 a month | A reporting tool needs PostgreSQL |
| OpenSearch or another vector database | The 753 passages fit in memory | There are tens of thousands of passages |
| ECS or EKS containers | They cost money while idle | Traffic is constant all day |
| WAF firewall | It has a monthly charge. Sign-in, rate limits and daily limits cover the demo | The address is widely shared |
| LangGraph or Bedrock Agents | The loop is short with fixed limits, and plain code is easier to test | A workflow must pause for days or choose its own steps |

## Detailed design

### Memory

Memory has three layers, and none of them stores facts about a claim. Status, amounts and remarks are read fresh from the claims database every time.

| Layer | What it keeps | Used for | Kept for |
| --- | --- | --- | --- |
| Working memory | Claim, policy, garage and the last question | Follow-ups such as "and for tyres?" | 30 days after the last message |
| Conversation history | Each question, answer, source list and time | Reopening a past conversation | 30 days |
| Recent claims | Numbers of the last five claims a person asked about | "Continue with CL-…" on the start page | 30 days |

Rules that keep it safe:

- Every record sits under the signed-in person's id, so one person's conversation id gives nothing to another.
- Opening an old conversation checks access again. Answers about a claim the person can no longer see are hidden.
- Phone numbers, emails and Aadhaar numbers are masked before anything is saved.
- A declined question adds nothing to working memory.
- Only working memory goes to the model. The full history never does, which limits cost and the effect of planted instructions.
- DynamoDB can take a few days to delete expired items, so the app also ignores anything past its date.
- People can delete one conversation or everything.
- If you share demo accounts with visitors later, those accounts get no history list, and their conversations last 24 hours and are tied to one browser.

One DynamoDB table holds it all:

| Partition key | Sort key | Contents |
| --- | --- | --- |
| `USER#<id>` | `PROFILE` | LaneSure id, role, demo flag |
| `USER#<id>` | `CONV#<conversation>` | Title, working memory, version, expiry |
| `USER#<id>` | `RECENT#<claim>` | Last asked time, expiry |
| `CONV#<id>#<conversation>` | `TURN#<time>` | Question, answer, sources, expiry |
| `LIMIT#<date>` | `USER#<id>` or `ALL` | Questions asked that day |
| `REVIEW#<claim>` | `RUN#<time>` | Claim file review (phase 5) |

The version number stops two open tabs from overwriting each other's working memory.

### Sign-in and roles

Today the app trusts the id and role in each request. On AWS the request carries only the question and a Cognito token.

1. Cognito checks the password and issues a token that expires after one hour.
2. API Gateway rejects a missing, expired or altered token.
3. Lambda looks up the person's LaneSure id and role in DynamoDB. An id or role sent by the browser is ignored.
4. The existing access rules then run unchanged.

Public sign-up is off. You start with three accounts: a customer, a claims executive and a claims manager. The manager account also needs a code from an authenticator app, so you see two-step sign-in working.

### API

| Call | Purpose | Phase |
| --- | --- | --- |
| `GET /me` | Name, role and questions left today | 1 |
| `POST /ask` | Ask a question | 1 |
| `GET /health` | Check the service is up, no sign-in | 1 |
| `GET /conversations` | List own conversations | 2 |
| `GET /conversations/{id}` | Reopen one, with access checked again | 2 |
| `DELETE /conversations/{id}` | Delete one | 2 |
| `DELETE /memory` | Delete everything about me | 2 |
| `POST /claims/{no}/reviews` | Start a claim file review, staff only | 5 |
| `GET /claims/{no}/reviews/latest` | Read the result | 5 |

`POST /signin` and the separate `/voice` page go away. Voice stays as a button in the chat page.

### Claims data and documents

The claims database (1.5 MB) and the 753 prepared passages ship inside the Lambda package. Nothing writes to them, every release carries a matching copy, and rollback restores both together.

When staff need to change claims, the tables move to Aurora DSQL. It is SQL, available in Mumbai, needs no private network and has a free monthly allowance. The existing queries would need testing on it first.

The app treats 18 December 2026 as today, because the sample data was written for that date. I would keep this and show the date on the page. Using the real date would make every sample claim look overdue.

### Models

| Step | Model | Reached through |
| --- | --- | --- |
| Read the question | Claude Haiku 5.5 | OpenRouter |
| Search by meaning | text-embedding-3-large | OpenRouter |
| Sort the passages | Cohere Rerank 5 Fast | OpenRouter |
| Write the answer | Claude Sonnet 5.5 | OpenRouter |
| Check the answer | Amazon Nova 2 Lite | Bedrock |
| Backup for reading and writing | Amazon Nova 2 Lite | Bedrock |

Questions and passages can be processed outside India, both by OpenRouter and by Nova's global endpoint. That is acceptable for fictional data and would need a fresh decision for real customers.

API Gateway stops any request at 30 seconds. Today's time limits can add up to more than that when a model is slow, so they will be cut to a total of 25 seconds.

### Agents

| Agent | Its one task | Limits | When |
| --- | --- | --- | --- |
| Question reader | Decide what is being asked and which tool should answer | Chooses from a fixed list. Never sees records | Exists today |
| Answer writer | Write an answer from the passages found | Uses only those passages | Exists today |
| Answer checker | Compare each statement with the passages, then accept it, ask for a rewrite or ask for another search | One retry per question | Phase 3 |
| Claim file reviewer | List missing and contradictory documents on one claim | Staff only. Suggests, never changes a claim | Phase 5 |
| Fraud triage | Collect warning signs with their sources | Managers only | Later |
| Customer updates | Draft a status message | A person approves every message | Later |

The checker is what makes this agentic RAG, because it decides what happens next:

1. **Supported:** the answer goes out.
2. **A statement is wrong or unsupported:** the writer gets that statement back and rewrites once.
3. **The passages do not cover the question:** the search runs once more with a reworded question, then the writer tries again.
4. **Still not supported:** the person is told the answer could not be confirmed and gets the closest passages.

The whole loop must finish within 25 seconds. If the checker itself fails, the answer goes out marked "not checked", and the failure is logged.

I tried Nova 2 Lite on five made-up drafts. It passed the correct one and caught three of the four faulty ones, in under 2.1 seconds each. It missed a "Yes" above an explanation that meant "No", so phase 3 includes tuning it on a larger set of faulty answers. If it still misses too many, Claude Haiku 5.5 does the checking.

Amounts, approval limits and access stay in code. The checker runs only on answers written by a model.

## Security and operations

**Access.** Each Lambda function gets its own role with access to only its table and its secret. The page's bucket is private. Staging and production are separate stacks, each with its own table and accounts.

**Abuse and cost.** The whole app allows 50 questions a day, of which 20 can be written by Claude. After that, status, payout and approval answers still work, and rule questions wait until the next day. The OpenRouter key for AWS has its own $5 monthly limit as a hard stop.

**Logs.** The app already writes one line per request without question text, ids or answers. Logs are kept for 30 days.

**Alarms.** You get an email for errors, slow answers, refused requests at the 10-at-once limit, model failures, and budget use at 20%, 50% and 80% of the credits.

**If OpenRouter fails.** Nova on Bedrock reads the question and writes the answer, and search falls back to keywords. If Bedrock fails too, the app uses its keyword rules and passage excerpts, as it does today.

**Releases.** Each release goes through these steps:

1. Run the scenario, guardrail and memory tests, and the Ragas check.
2. Deploy to staging, sign in as each role and ask a few questions.
3. Wait for your approval.
4. Deploy to production. If errors rise, switch back to the previous version.

Scenario tests need many different LaneSure ids. They call the staging function directly with AWS permissions, so the public API never accepts an id in a request.

**Recovery.** DynamoDB keeps a rolling backup. Everything else can be rebuilt from the repository, which is public and must never hold a key.

## Cost

If you used every daily allowance all month, OpenRouter would cost about $4.65 and AWS under $3. Low traffic will cost much less. The figures below are that maximum: 1,500 questions, 600 of them written by Claude.

| Item | Most per month | Basis |
| --- | --- | --- |
| Lambda, Cognito, CloudFront | $0 | Far inside the monthly free allowances |
| API Gateway and DynamoDB | Under $0.10 | $1.05 per million calls, $0.71 per million writes |
| S3, logs, alarms | Under $1 | Small volumes, my estimate |
| Nova answer checks | About $1.50 | My estimate, $0.35 per million tokens in and $2.95 out |
| **AWS total** | **Under $3** | Paid from credits until 1 July 2027 |
| Written answers | $4.20 | About $0.007 each, measured on the current app |
| Reading questions | $0.45 | About $0.0003 each |
| **OpenRouter total** | **$4.65** | Held by the daily limits, shared by production and staging. Hard stop at $5 on the key |

Rewrites count towards the 20 written answers a day, so a retry cannot push the total past the limit.

The live Vercel site uses a separate OpenRouter key, so one site cannot use up the other's budget.

Sources: [free plan](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/free-tier-plans.html), [Lambda free tier](https://aws.amazon.com/pm/lambda/), [Cognito pricing](https://aws.amazon.com/cognito/pricing/), [CloudFront FAQ](https://aws.amazon.com/cloudfront/faqs/), [Aurora DSQL pricing](https://aws.amazon.com/rds/aurora/dsql/pricing/), [API Gateway limits](https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-quotas.html). Mumbai unit prices come from the AWS price list, and model prices from OpenRouter, both on 1 January 2027.

## Plan

Each phase ends with a working app, so you can stop after any of them. The times are my rough estimates, including tests and deploys. They assume you answer quickly when a step needs you.

| Phase | What gets built | Done when | What you learn | Time |
| --- | --- | --- | --- | --- |
| 0. Prepare the account | Budget, alert emails, secret storage, the CloudFormation file | A test alert reaches your inbox | Cost control, infrastructure as code | 20 min |
| 1. Live with real sign-in | Staging and production: CloudFront, S3, Cognito, API Gateway, Lambda, daily limits, logs, alarms | Staging passes 110 of 110 scenarios and 44 of 44 guardrails. Forged ids and altered tokens are refused | Serverless hosting, tokens and roles, staging before production | 75 min |
| 2. Memory | Saved conversations, history list, recent claims, delete buttons | Follow-ups work after a restart. One account cannot open another's conversation. Expired items never show | Managing state outside the server, data expiry | 45 min |
| 3. Answer checker | The check, rewrite and second-search loop on Bedrock, with Nova as backup | It catches more faulty answers than it misses, rejects almost no correct ones, and scenarios stay at 110 | Agent loops with limits, model fallback, evaluation | 60 min |
| 4. Release and recovery | GitHub Actions pipeline with your approval step, dashboard, load test, rollback rehearsal, short runbook | A change goes from commit to production through the pipeline, and a rollback works | CI/CD, monitoring, incident recovery | 60 min |
| 5. Claim file reviewer | Queue, second Lambda, review panel for staff | It finds the planted gaps in test claims and invents none | Background agents and queues | Later session |

### How you learn each step

Every step follows the same five parts:

1. **Why:** the problem, the options and the reason for our choice, before anything is built.
2. **Build:** the real template or code, explained part by part.
3. **See it:** where to find it in the AWS console and what to look at.
4. **Break it:** one small experiment, such as sending an altered token and watching it get refused.
5. **Explain it back:** three design questions, answered from memory and then reviewed.

The build does not wait for your answers, so you can catch up on a lesson later.

| Lesson | What it covers |
| --- | --- |
| 0. Architecture and trade-offs | Serverless or containers, where state lives, why no vector database |
| 1. Account, cost and infrastructure as code | Budgets, least privilege, repeatable environments |
| 2. Hosting and sign-in | Tokens, who you are versus what you may do, staging and production |
| 3. Memory | Kinds of memory, data modelling, privacy, expiry, two tabs writing at once |
| 4. Agentic RAG | Agent loops, grounding, evaluation, fallback, cost and delay per question |
| 5. Release and recovery | CI/CD without stored keys, monitoring, rollback, incident response |
| 6. Background agents | Queues, retries, human approval |

The last lesson turns the project into a two-minute and a ten-minute walkthrough.

### If time runs short today

Phases 0 to 2 come first, because sign-in and memory are the base for everything else. Then phase 3, then phase 4. Anything unfinished moves to the next session, and the app stays live as it is.

### What you do today

This is about 20 minutes in total. I will send exact steps when each one is due.

1. Approve this plan.
2. Click the confirmation link in the alert email from AWS.
3. Put the OpenRouter key into Parameter Store. Never send it in chat.
4. Open the three invitation emails, set your passwords and add the authenticator app for the manager account.
5. Try staging, then approve each production release.

### How I work on it

All AWS work lives in its own branch, `main-aws`, created from `main`.

| Branch | Deploys to | Holds |
| --- | --- | --- |
| `main` | Vercel, as today | The hackathon version |
| `main-aws` | AWS staging, then production after your approval | The production version |

Vercel is told to ignore `main-aws`, so the live site is not touched. There is no merge back to `main`. A fix that both versions need is copied across on purpose.

The AWS files sit together in `docs/aws/`:

- `PLAN.md`: this plan
- `WorkLog.md`: what was done, when, and the evidence
- `DecisionLog.md`: each choice, the alternatives and the trade-off
- `learn/`: one lesson per phase

I update both logs in the same commit as the work they describe. Until the pipeline exists, I deploy through the AWS connection you have already set up.

### After today

- Build the claim file reviewer (phase 5).
- Rehearse restoring the DynamoDB table from a backup.
- Fix the two known wrong answers, and steady the question reading.
- By 1 June 2027, decide whether to upgrade the account or remove everything with one command.

## Risks

| Risk | What the plan does |
| --- | --- |
| Today's time runs out | Every phase leaves a working app, and the order puts the most useful parts first |
| A service is refused on the free plan | Staging is built first, so this shows up in phase 1. I would bring you an alternative before changing the design |
| The checker rejects good answers or misses bad ones | It goes live only if it passes its test. Otherwise it stays switched off |
| The $5 runs out | Daily limits, then Nova as the backup writer |
| GitHub blocks my pipeline file | You add that one file yourself from a link I send. Deploys continue through the AWS connection |
| The account closes on 1 July 2027 | Everything can be rebuilt from the repository. Saved conversations would be lost |

I have assumed the claims data stays fictional. Real customer data would need a privacy review, models hosted in India and a formal security assessment.
