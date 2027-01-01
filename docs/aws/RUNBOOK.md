# Runbook

What to do when an alarm email arrives. Everything is in the **Mumbai** region (`ap-south-1`).

## First two minutes

1. Open **CloudWatch → Dashboards → claims-assistant-production**. Is one line up, or all of them?
2. Did a release just go out? Look at **GitHub → Actions → AWS release**. If so, roll back first and investigate after.

## By alarm

| Alarm | Likely cause | Look at | Do |
|---|---|---|---|
| `errors` | A crash or a 29-second time-out | Lambda → `claims-assistant-production-api` → Logs, search `Traceback` or `Task timed out` | Roll back if it began with a release |
| `answer-failures` | The code raised an error and apologised | Same log, search `"error": "` | Fix forward. People can still ask other questions |
| `slow` | A model provider is slow | `"steps"` in the log lines: which step grew? | Usually passes. Nova takes over when Claude times out |
| `throttles` | More than 10 requests at once on this account | Dashboard, *Failures* | Ask AWS for a higher Lambda limit (Service Quotas) |
| `model-failures` | The key's $5 monthly limit or the account's credit is used up, or the key was removed | OpenRouter's activity page; `model_failed` or `key_missing` in the log | Add credit, or replace the key (below). Nova answers meanwhile |
| Budget email | Usage grew | Billing → Cost Explorer, by service | Find the service, then decide |

## Roll back

Every package stays in the release bucket for 90 days, named after its commit.

1. **GitHub → Actions → AWS release**. Open the last run that was good.
2. Choose **Re-run jobs** on the *production* job, and approve it.
3. That run deploys its own commit again: the package, the template and the page.

The database is not rolled back. That is deliberate: conversations saved since the release must survive. It also means a release must never change saved rows in a way that the release before it cannot read.

## Replace the model key

1. Create a new key at OpenRouter, with a monthly limit of $5.
2. **Systems Manager → Parameter Store → /claims-assistant/openrouter-key → Edit**. Paste it.
3. Running instances keep the old key until they are replaced. Re-run the last production job, or wait for a quiet spell.

## Add a person

1. **Cognito → User pools → claims-assistant-production → Users → Create user.** Let Cognito email the first password.
2. Copy the user's **sub**.
3. **DynamoDB → claims-assistant-production-data → Create item:** `pk` = `USER#<sub>`, `sk` = `PROFILE`, `lanesure_id`, `role`, `name`.

Until step 3 is done the person can sign in but sees nothing. That is the safe way round.

## Restore the table

Production keeps 35 days of continuous backup. **DynamoDB → Tables → claims-assistant-production-data → Backups → Restore** makes a *new* table. Check it, then copy rows back. This has not been rehearsed yet.
