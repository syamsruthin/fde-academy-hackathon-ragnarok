# Decision log: AWS version

Every design choice, what else was possible, and what it costs us. Newest at the bottom.
Status: **Proposed** (waiting for approval), **Accepted**, **Superseded**. Numbers start with A, so they never clash with the D numbers in the root log.

| # | Date | Decision | Why | Alternatives | Trade-off | Status |
|---|---|---|---|---|---|---|
| A-001 | 1 Jan 2027 | Serverless: CloudFront, API Gateway, Lambda, Cognito, DynamoDB | Traffic is very low, so paying only for use matters most | Containers on ECS, one EC2 server | First request after a quiet spell is slower. A request must finish in 30 s | Accepted |
| A-002 | 1 Jan 2027 | Region: Mumbai | The account policy blocks Lambda in the two other regions tried, and the users are in India | North Virginia | Some models reach Mumbai later | Accepted |
| A-003 | 1 Jan 2027 | Claude stays on OpenRouter | This account cannot use Claude on Bedrock, and the current set-up scores 110 of 110 | Move everything to Nova | A second bill, and text leaves AWS | Accepted |
| A-004 | 1 Jan 2027 | Nova 2 Lite on Bedrock checks answers and is the backup writer | A different model family does not mark its own work, and one provider failing does not stop the app | Claude Haiku 5.5 as the checker | Missed 1 of 4 faults in the first try, so it must pass a larger test first | Accepted |
| A-005 | 1 Jan 2027 | The server looks up the role. Anything the browser says about identity is ignored | The hackathon version trusts the id and role in the request | Put the role in the token | One extra read per question, but a role change works at once | Accepted |
| A-006 | 1 Jan 2027 | Three memory layers in one DynamoDB table. Claim facts are never saved as memory | A saved status or amount goes out of date, and could be shown after access is removed | PostgreSQL, Redis, or sending the whole history to the model | Queries must be planned around the keys | Accepted |
| A-007 | 1 Jan 2027 | Claims data stays a read-only SQLite file in the package | Nothing writes to it, and code and data roll back together | RDS, Aurora DSQL | Every data change is a release. Moves to DSQL when something must write | Accepted |
| A-008 | 1 Jan 2027 | Passages stay in memory, with no vector database | There are 753 passages | OpenSearch, pgvector | Must be revisited at tens of thousands of passages | Accepted |
| A-009 | 1 Jan 2027 | The agent loop is plain Python with one retry and a 25 s limit | Short, easy to test, and no new dependency | LangGraph, Bedrock Agents | We write the state handling ourselves | Accepted |
| A-010 | 1 Jan 2027 | Long-lived branch `main-aws`, deployed to AWS. `main` stays on Vercel. No merge back | syamsruthin asked for the branch. Keeps the hackathon version as it was | Feature branch merged into `main` | A fix both need must be copied across | Accepted (syamsruthin asked for the branch; plan approved) |
| A-011 | 1 Jan 2027 | Every phase has a lesson, and logs are updated in the same commit as the work | syamsruthin asked to learn every step | Write the documents at the end | Each phase takes a little longer | Accepted |
| A-012 | 1 Jan 2027 | `vercel.json` turns off Vercel builds for `main-aws` | AWS pushes should not create Vercel previews | Leave previews on | None for the live site, which builds from `main` | Accepted |
| A-013 | 1 Jan 2027 | The GitHub pipeline moves from phase 4 to phase 1. Phase 4 keeps the dashboard, load test, rollback rehearsal and runbook | Every deploy then follows the same path from the first day, and each release can be traced to a commit | Deploy by hand until phase 4 | Phase 1 takes longer | Accepted |
| A-014 | 1 Jan 2027 | GitHub signs in to AWS with OIDC. CloudFormation uses a separate role, and every app role sits under a permissions boundary | No stored AWS key, and a bad template cannot create a powerful role | An IAM user with an access key in GitHub secrets | More setup, and a new AWS service needs a change to the roles first | Accepted |
| A-015 | 1 Jan 2027 | Budgets count usage before credits | With credits included, the cost reads zero until they run out | The default setting | The figure is higher than what is actually paid | Accepted |
