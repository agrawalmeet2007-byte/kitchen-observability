# Kitchen watch

A Python and SQLite observability service for 12 cloud kitchens. The local demo starts with 300 simulated order requests. Mumbai has an elevated failure rate and Hyderabad has slow responses. Click an outlet or expand an alert to find a request ID and its JSON event.

## Run the demo

Use Python 3.11 or newer. The service and tests use only the standard library. On Windows, extract the whole project and double-click **start-demo.cmd**. In VS Code, open the folder containing this file, select **run_demo.py** and choose **Run Python File**. The launcher starts the simulation and opens the dashboard in your browser.

From a terminal in the project root, run the following commands. Windows also accepts `py` in place of `python3`.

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
