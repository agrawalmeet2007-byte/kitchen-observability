# Kitchen watch

A Python and SQLite observability service for 12 cloud kitchens. The local demo starts with 300 simulated order requests. Mumbai has an elevated failure rate and Hyderabad has slow responses. Click an outlet or expand an alert to find a request ID and its JSON event.

## Run the demo

Use Python 3.11 or newer. The service and tests use only the standard library. On Windows, extract the whole project and double-click **start-demo.cmd**. In VS Code, open the folder containing this file, select **run_demo.py** and choose **Run Python File**. The launcher starts the simulation and opens the dashboard in your browser.

From a terminal in the project root, run the following commands. On Windows use `py -X utf8` in place of `python3`.

```sh
python3 run_demo.py
```

Open http://127.0.0.1:8080/ if the browser stays closed. Keep the terminal open. Press Ctrl+C to stop. A separate terminal can run these checks while the demo is running.

```sh
python3 scripts/smoke.py
python3 -m unittest discover -s tests -v
```

The simulator adds ten observations per outlet every 30 seconds. A restart reuses demo.sqlite3, so the first five-minute window may contain earlier demo data.

## Review the project

- [Data flow and design decisions](DESIGN.md)
- [Deployment check from a fresh demo instance](docs/deployment-proof.txt)
- [Automated tests](tests/test_stack.py)
- [Run and debug on Windows in VS Code](docs/WINDOWS.md)
- [Code walkthrough and sample request](docs/CODE-TOUR.md)
- [Alert rules and on-call runbook](docs/RUNBOOK.md)
- [Configuration, secrets and rollback](docs/DEPLOYMENT.md)
- [Docker check](docs/docker-check.txt) and [test screenshot](docs/passing-tests.png)
- [Five-minute captioned demo and dashboard screenshot](https://github.com/agrawalmeet2007-byte/kitchen-observability/releases/tag/kitchen-demo-v1)
- [Project review PDF](docs/project-review.pdf) and [retrospective](docs/RETROSPECTIVE.md)
- [Submission links](docs/SUBMISSION.md)

## What to look for

A fresh demo begins with 25 requests at each of 12 outlets. Network-wide, three requests failed out of 300. The outlet view shows why that 1% average is misleading.

| Outlet | 5xx rate | p95 latency | Incident |
| --- | ---: | ---: | --- |
| Mumbai, K03 | 12% | 362 ms | Server errors |
| Hyderabad, K09 | 0% | 1,860 ms | Slow responses |

The service checks a rolling five-minute window every five seconds. With at least 20 observations at one outlet, a 5xx rate of 5% or more or a p95 above 1,200 ms opens an incident. Click the request ID to read a sample JSON event. The demo keeps generating these two faults. Automated tests also exercise recovery.

## Collector API

| Route | Result |
| --- | --- |
| `GET /` | Dashboard with outlet details, incident history and request search |
| `GET /healthz` | Readiness of the background evaluator |
| `GET /metrics` | JSON totals and individual outlet metrics |
| `GET /alerts` | Active incidents and up to 30 recent state changes |
| `GET /request?id=...` | Retained JSON observation |
| `POST /events` | One observation with outlet, operation, HTTP status, milliseconds and paise |

Each outlet should forward an opaque, unique `X-Request-ID` for each observation and reuse it on retries. The collector records receipt time. The dashboard formats ₹ amounts with Indian digit grouping and displays dates as DD/MM/YYYY in IST. Numeric API fields use raw integers for paise and milliseconds.

The demo runs locally without authentication. For a private deployment, follow the deployment guide and start the collector without `--demo`. Other than readiness, endpoints require a token in that mode. Real outlet integration, external paging and long-term log storage need client infrastructure. The deployment evidence here comes from a disposable Docker container on GitHub Actions.
