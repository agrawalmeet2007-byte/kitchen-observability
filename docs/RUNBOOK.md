# On-call runbook

Check the dashboard timestamp in IST first. A fresh /healthz response should be HTTP 200 and ready should be true. Page the service owner if readiness fails for 20 seconds, the process exits or a normally busy outlet stops sending data. Check disk space, volume permissions and the collector logs before assuming a kitchen failure. An external uptime checker should probe /healthz from the private network.

Both rules use the last five minutes, per outlet, evaluated every five seconds. They require 20 or more observations. Low data leaves an existing incident open. With sufficient fresh traffic, recovery emits one resolved transition. Find both transitions in Incidents and /alerts. A firing event carries a sample request ID. Search it in the dashboard or in the JSON log stream. Logs contain no customer details. Keep request IDs opaque.

## Server errors

**Trigger**  HTTP 500–599 responses make up at least 5% of an outlet's requests.

1. Expand Server errors and open its request ID. Note the outlet, operation, status and time. Count other 5xx responses in that outlet's recent requests.
2. Compare neighbouring outlets. Check the affected service and its upstream provider for timeouts or unavailable capacity. Match the first failure to the deployment log.
3. If a rollout caused the spike, follow the rollback plan. For a dependency outage, escalate to its owner and pause unsafe order retries. Never replay payments to test recovery.
4. Confirm the rate falls below 5% with at least 20 observations. Check the resolved transition and watch a further five-minute window. Escalate recurring errors or an ongoing outage after five minutes to the on-call lead.

## Slow responses

**Trigger**  The nearest-rank 95th percentile exceeds 1,200 ms. Exactly 1,200 ms is within the limit.

1. Open the sample request. Check the operation and duration. A successful HTTP status can still be slow. Check whether the same operation is slow at other outlets.
2. Compare queue depth, database waits and dependency timings in the affected application's own tooling. Start with changes around the first firing time.
3. Pause non-essential jobs, restore known capacity, or roll back the release linked to the regression. Escalate to the dependency owner if its timings dominate.
4. Confirm p95 is at most 1,200 ms with sufficient traffic and a resolved transition. Watch another window. Escalate if the condition persists for five minutes.

Treat the simulator's two deliberate faults as exercises. Neither a synthetic transaction nor an alert should cause a real refund or order retry.
