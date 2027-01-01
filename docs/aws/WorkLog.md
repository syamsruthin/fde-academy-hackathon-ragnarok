# Work log: AWS version

What was done, when, and what came out of it. Newest at the bottom, times in IST. Updated in the same commit as the work.
This repository is public: no keys, account numbers, email addresses or credit balances here.

| Time (IST) | Who | What was done | Result or evidence | Next |
|---|---|---|---|---|
| 1 Jan 2027, 3:50 PM | Claude | Read-only check of the AWS account, and short test prompts to Bedrock | Mumbai works. Lambda limit is 10 at once. Bedrock refuses Claude Haiku 5.5, Sonnet 5.5 and Sonnet 5.6, and answers with Nova and Titan | Design around these |
| 1 Jan 2027, 3:51 PM | Claude | Measured the app as a Lambda package, on a laptop-class machine and not in Lambda | About 38 MB zipped in two parts. Loads in 0.8 s with about 90 MB of memory | Measure again in Lambda |
| 1 Jan 2027, 3:55 PM | Claude | Wrote the architecture and plan | [PLAN.md](PLAN.md) | Review by syamsruthin |
| 1 Jan 2027, 4:12 PM | syamsruthin | Set the goal (learn production deployment), a same-day finish, $5 a month for models, and the CloudFront address | Plan reworked | |
| 1 Jan 2027, 4:15 PM | Claude | Tried Nova 2 Lite as an answer checker on 5 made-up drafts | Passed the 1 correct draft, caught 3 of 4 faulty ones, 1.4 to 2.1 s each. Missed a "Yes" above an explanation that meant "No" | Tune on a larger set in phase 3 |
| 1 Jan 2027, 4:34 PM | syamsruthin | Asked for the `main-aws` branch, logs, the plan in the repository, and teaching at every step | A-010, A-011 | |
| 1 Jan 2027, evening | Claude | Created `main-aws` with the plan, both logs, the diagram and lesson 0. Told Vercel to ignore the branch | This commit. Nothing created in AWS | Approval to start phase 0 |
| 1 Jan 2027, 4:39 PM | syamsruthin | Approved the plan | Phase 0 started | |
| 1 Jan 2027, 4:45 PM | Claude | Created the stack `claims-assistant-foundation` from [infra/foundation.yaml](../../infra/foundation.yaml) | CREATE_COMPLETE. Two budgets, alert topic, release bucket, GitHub sign-in, deploy roles and the permissions boundary | syamsruthin: subscribe to alerts, store the model key, set the GitHub approval |
| 1 Jan 2027, 4:50 PM | Claude | Wrote lesson 1 | [01-account-and-foundation.md](learn/01-account-and-foundation.md) | Phase 1 |
| 1 Jan 2027, 4:52 PM | Claude | Wrote the AWS entry point, sign-in page, application stack and release pipeline | 15 entry-point checks, 44 access cases, 95 robustness cases and 48 calculator checks pass without AWS | First staging release, once the repository variable is set |
| 1 Jan 2027, 4:56 PM | Claude | Wrote saved memory: history, recent claims, delete | 19 memory checks pass against a stand-in database | Try it on staging |
| 1 Jan 2027, 4:57 PM | Claude | Wrote lessons 2 and 3 | [learn/](learn/README.md) | Phase 3 |
| 1 Jan 2027, 5:02 PM | Claude | Built and measured the answer checker | On 80 answers: 49 of 53 faulty caught, 22 of 27 correct accepted, 0.8 s. Three versions compared (A-020, A-021). 11 loop checks pass with stand-in models | Measure the whole loop on staging |
| 1 Jan 2027, 5:06 PM | syamsruthin | Confirmed the alert email, stored the model key, set the GitHub variable and the production reviewer | Checked in AWS: subscription confirmed, parameter is a SecureString | |
| 1 Jan 2027, 5:07 PM | Claude | First staging release failed at the AWS sign-in | CloudTrail showed that GitHub sends the owner and repository with their ids. Trust rule corrected | Release again |
| 1 Jan 2027, 5:11 PM | Claude | Second staging release failed: API Gateway wants a request id in its log format | Fixed, and the empty stack removed | Release again |
| 1 Jan 2027, 5:12 PM | syamsruthin | Created an own OpenRouter key with a $5 monthly limit and put it in Parameter Store | | |
| 1 Jan 2027, 5:20 PM | Claude | **Staging is live** at https://d35hz42hp2abd9.cloudfront.net | All release tests pass: sign-in checks, memory through the real address, 110 of 110 scenario points, 44 of 44 access cases, checker thresholds. Middle answer time 0.9 s | Create the three accounts; production |
| 1 Jan 2027, 5:25 PM | Claude | Asked 21 rule questions on staging to measure the whole loop | 20 right, 1 correct answer withheld, fixed in A-025. Written answers took 4 to 9 seconds | |
| 1 Jan 2027, 5:30 PM | Claude | The next staging release failed three memory tests | The tests had used up the daily allowance of 10 questions. The test account is now exempt, on staging only | Load test |
| 1 Jan 2027, 5:39 PM | syamsruthin | Signed in on staging as the customer and the claims executive | Works | |
| 1 Jan 2027, 5:48 PM | syamsruthin, Claude | **Production is live** at https://d1888israxklwk.cloudfront.net, commit aa04ffa, approved by syamsruthin | Answers questions, refuses requests without a sign-in, has no test door. Authenticator codes and deletion protection are on, and all ten alarms read OK | Load test, rollback rehearsal |
| 1 Jan 2027, 5:50 PM | Claude | Load test on staging, run by the release pipeline | 8 people at once, 40 of 40 claim status questions answered. Half within 1.5 s, slowest 3.9 s | Rollback rehearsal by syamsruthin |

## Blockers

| Since | Blocker | Owner | Resolved |
|---|---|---|---|
| 1 Jan 2027 | Approval to start phase 0 | syamsruthin | 1 Jan, 4:39 PM |
| 1 Jan 2027 | Alert subscription, model key in Parameter Store, `AWS_ACCOUNT_ID` variable and the `production` reviewer in GitHub | syamsruthin | 1 Jan, 5:06 PM |
| 1 Jan 2027 | The `production` environment in GitHub has a branch rule but no required reviewer yet, so the pipeline stops after staging | syamsruthin | 1 Jan, 5:33 PM |
