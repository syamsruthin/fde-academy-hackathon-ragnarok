# Lesson 5: release and recovery

**After this lesson you can** explain how you know production is healthy, what happens under load, and how you get back to a good version.

Files: [infra/app.yaml](../../../infra/app.yaml) (Alarms and Dashboard), [RUNBOOK.md](../RUNBOOK.md), [tools/aws/load_test.py](../../../tools/aws/load_test.py).

## 1. Why: everything breaks, so plan the way back

Two numbers describe how well a team recovers:

- **Time to detect:** how long until someone knows. Alarms shorten it.
- **Time to restore:** how long until users are fine again. Rollback shortens it.

Finding the cause is *not* in that list. First restore, then investigate.

## 2. Build

### Logs, metrics, alarms

| | Answers | Ours |
|---|---|---|
| **Logs** | What happened to this request? | One JSON line per question: time per step, route, checker result. Never the question or an id |
| **Metrics** | How is it going overall? | Counted from the logs by filters, plus what AWS measures itself |
| **Alarms** | Must a person act now? | Five, all to one topic |

An alarm should mean "do something", and the runbook should say what. An alarm that people learn to ignore is worse than none.

One alarm is easy to miss. Our code catches errors and apologises politely, so Lambda sees a success. Without the `answer-failures` alarm, a completely broken assistant would look healthy.

### Percentiles, not averages

If 95 people wait 1 second and 5 wait 20, the average is 2 seconds, which nobody experienced. **p95** is the time that 95 in 100 requests beat. Watch p50 for the usual experience and p95 for the bad one.

### Rollback

A package is named after its commit and kept for 90 days. Rolling back means re-running the production job of an older release. Nothing is rebuilt, so you get exactly what worked before.

*Alternatives:* **Blue/green** runs old and new side by side and switches the traffic. **Canary** sends the new version 10% of the traffic first. Both need enough traffic to notice a problem, and we have a handful of questions a day.

**Data does not roll back.** A release that changes how rows are written must still let the previous release read them.

## 3. See it

1. **CloudWatch → Dashboards → claims-assistant-staging.**
2. **CloudWatch → Logs Insights**, log group `/aws/lambda/claims-assistant-staging-api`:

```
filter event = "ask"
| stats count() as questions, pct(ms, 50) as p50, pct(ms, 95) as p95 by route
| sort questions desc
```

Which kind of question is slowest, and why?

## 4. Break it

Set off an alarm on purpose. In **Lambda → claims-assistant-staging-api → Test**, send the event `{}`. The function raises "unknown event", and the `errors` alarm should email you within about five minutes. Follow the runbook from the top, as if you did not know the cause.

## 5. Explain it back

1. Production answers are suddenly slow. Walk through what you look at, in order.
2. This account runs at most 10 requests at once. Answers take about 1 second, and up to 7 when a model writes them. Roughly how many questions a minute can it take, in each case?
3. A release changed the shape of saved conversations, and now you must roll back. What goes wrong, and how would you have released it instead?

<details>
<summary>Hints</summary>

1. Did a release go out? One step or all? The `steps` in the log separate our code from the model providers.
2. Capacity is about concurrency ÷ time. 10 ÷ 1 s is 600 a minute. 10 ÷ 7 s is about 85.
3. The old code cannot read the new rows. Release in two steps: first code that reads both shapes, later code that writes the new one.

</details>
