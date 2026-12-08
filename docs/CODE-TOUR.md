# Follow one order through the code

Imagine Mumbai reports a failed order worth ₹495.00. Its service took 231 ms to return HTTP 503. Kitchen watch records the outcome so an operator can investigate it. It does not place the order or charge the customer.

## 1. Start the service

[run_demo.py](../run_demo.py) switches to its own folder, selects the local demo database and calls [server.main](../kitchen/server.py) with the demo and browser options. This is why you can run it directly in VS Code.

- **main** reads the environment and command-line options, starts the web server and background thread, and shuts both down on Ctrl+C.
- **make_server** checks the token in collector mode, opens the database, loads simulated traffic in demo mode and computes the first dashboard snapshot.
- **simulator.batch** in [simulator.py](../kitchen/simulator.py) creates 25 observations per outlet at startup. It adds predictable failures for K03 and delays for K09. Each batch gets a fresh ID prefix.
- **evaluate** updates metrics every five seconds. In demo mode it also adds ten requests per outlet every 30 seconds. If storage fails it logs the error and stops advancing the readiness timestamp until a successful update.

## 2. Receive the observation

The [HTTP handler](../kitchen/server.py) accepts a JSON object at `POST /events`. Try this in a second PowerShell terminal while the demo runs.

```powershell
$headers = @{"X-Request-ID" = "practice-k03-001"}
$body = '{"outlet":"K03","operation":"order","status":503,"ms":231,"paise":49500}'
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8080/events" -Headers $headers -ContentType "application/json" -Body $body
```

Search for **practice-k03-001** in the dashboard. The 503 belongs to the simulated order. The collector itself returns HTTP 201 for saving that record. Repeat the same command and the collector returns HTTP 200 with the original observation. Changing the data while keeping that ID produces HTTP 409.

- **setup** sets a socket timeout. **log_message** disables the default access log so query strings stay out of it.
- **authorized** checks a bearer token or the operator login outside demo mode. **do_POST** checks the route, content type and body size before passing the observation to storage.
- **reply** writes JSON or HTML and response headers. For accepted observations it returns the request ID.
- **do_GET** handles the dashboard, request lookup and monitoring endpoints. The public health check returns 503 if the last successful evaluation is at least 20 seconds old.

## 3. Save the request and calculate metrics

Open [monitor.py](../kitchen/monitor.py). The **Monitor** class owns the SQLite file.

| Function | Responsibility |
| --- | --- |
| `__init__` and `connect` | Create request, alert and history tables and open connections whose rows can be read by column name. |
| `validate` | Accept only the five expected fields and check their types, ranges, outlet and request ID. |
| `record` | Generate an ID when needed, insert the request once and compare repeated data. A mismatch raises `Conflict`. Only a new observation writes a request log. |
| `lookup` | Find one retained request by its ID. |
| `event` and `emit` | Build a structured event and write one JSON line to standard output. |
| `stamp`, `number`, `rupees` | Format times in IST and group Indian digits. For example, 123456789 paise displays as ₹12,34,567.89. |
| `metrics` | Count requests and 5xx errors, calculate the error percentage and p95 latency, and sum only successful order values. |
| `snapshot` | Remove expired observations and history, group the last five minutes by outlet, apply both alert rules, and save each change of state. |

For 25 response times, p95 is the 24th value after sorting from fastest to slowest. Mumbai's three failures give 3 ÷ 25 × 100 = 12%. Hyderabad's p95 is 1,860 ms even though all 25 orders succeeded. An outlet with fewer than 20 observations shows low data. It needs a fresh, sufficient sample to close an incident.

## 4. Display and check the result

In [dashboard.py](../kitchen/dashboard.py), **percent** and **latency** format metric values. **trace_link** builds a safe search link. **table** lays out column headings and rows. **events** highlights errors and slow responses. **view** selects the outlet list, history, request details or a single outlet. [dashboard.css](../kitchen/dashboard.css) controls the layout.

The [smoke test](../scripts/smoke.py) uses **fetch** to read an HTTP response, **read** to parse JSON and **check** to confirm the dashboard agrees with the API. The [recorder](../scripts/record.py) drives a real browser through the demo and adds captions. Neither script is needed to start the service.
