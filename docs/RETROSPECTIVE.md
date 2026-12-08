# What the first 300 requests taught me

The overall error rate looked fine at first. Three out of 300 simulated orders failed, just 1%. Then I opened Mumbai. All three failures belonged to that one outlet, so its actual error rate was 12%. That was the clearest reason to check each kitchen separately.

## What worked

Linking each alert to an example request made it easy to see what happened. The Mumbai request returned HTTP 503 in 231 ms. In Hyderabad the order succeeded with HTTP 201, but it took 1,860 ms. An alert based only on errors would have missed Hyderabad.

One less obvious case was a kitchen going quiet. With too few requests, the dashboard shows low data and keeps an existing incident open. A test checks that the incident closes only after enough healthy requests arrive.

## What went wrong

The first Docker check tried to contact the service while it was still starting. The connection dropped and the workflow failed. I changed the check to wait for a successful readiness response, with a limited number of retries. The next deployment passed. The [Docker report](docker-check.txt) includes both sample IDs.

## What I would change

I would start with one real outlet and compare the alerts with its order logs during a lunch rush. The current thresholds are starting points. A quiet outlet might rarely reach 20 requests in five minutes. I would measure that gap before changing the rule.

The current release uses one SQLite database and displays incidents locally. Before a wider rollout, I would test peak traffic and a restore from backup, then send a test alert through the client's on-call channel and confirm someone receives it. The Docker exercise used simulated orders and did not contact customers.
