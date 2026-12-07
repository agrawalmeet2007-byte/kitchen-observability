"""Capture a five-minute guided browser demonstration against the running demo."""
import html
import json
import os
import subprocess
from pathlib import Path
from time import monotonic
from urllib.request import urlopen

from playwright.sync_api import sync_playwright

BASE = os.getenv("BASE_URL", "http://127.0.0.1:8080")
OUT = Path("evidence")
OUT.mkdir(exist_ok=True)


def read(path):
    with urlopen(BASE + path, timeout=10) as response:
        return json.load(response)


def exhibit(heading, text):
    # The evidence screens display text from the running service or the repository.
    page.set_content(f"""<meta charset="utf-8"><style>
    body{{margin:0;padding:45px 60px;background:#103d38;color:#f6f3e7;font-family:Arial}}
    h1{{font:44px Georgia;margin:20px 0 25px}} small{{color:#f1bb74;font-size:17px}}
    pre{{white-space:pre-wrap;font:21px/1.55 monospace;max-width:1140px}}
    </style><small>KITCHEN WATCH &nbsp; / &nbsp; DEPLOYMENT EVIDENCE</small>
    <h1>{html.escape(heading)}</h1><pre>{html.escape(text)}</pre>""")


def show(heading, caption):
    global index
    index += 1
    page.evaluate("""([n, title, note]) => {
      document.querySelector('#captions')?.remove()
      const bar = document.createElement('aside')
      bar.id = 'captions'
      bar.style.cssText = 'position:fixed;left:0;right:0;bottom:0;background:#102c29;color:white;border-top:4px solid #f8be79;padding:15px 38px 19px;z-index:1000;font:22px/1.33 Arial;min-height:116px;box-sizing:border-box;box-shadow:0 -10px 35px #123e3912'
      const heading = document.createElement('div')
      heading.style.cssText = 'font:bold 16px Arial;color:#f8be79;margin-bottom:7px;letter-spacing:1px'
      heading.textContent = n + ' / 25     ' + title.toUpperCase()
      bar.append(heading, document.createTextNode(note))
      document.body.append(bar)
    }""", [str(index).zfill(2), heading, caption])
    # Keep a slow interaction from accumulating drift across the entire recording.
    page.wait_for_timeout(max(500, int((origin + index * 12 - monotonic()) * 1000)))


def go(path="/"):
    page.goto(BASE + path, wait_until="domcontentloaded", timeout=15000)
    # Keep the caption in view during each shot. Revisit the server for fresh samples.
    page.evaluate("document.querySelector('meta[http-equiv=refresh]')?.remove()")
    page.evaluate("window.scrollTo(0,0)")


def focus(selector):
    selector.evaluate("e=>e.scrollIntoView({block:'center',behavior:'smooth'})")
    selector.hover()
    page.wait_for_timeout(600)


if __name__ == "__main__":
    alerts = read("/alerts")["active"]
    error_id, slow_id = (a["request_id"] for a in alerts)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        size = {"width": 1280, "height": 800}
        context = browser.new_context(viewport=size, record_video_dir=str(OUT / "raw"),
                                      record_video_size=size, locale="en-IN", timezone_id="Asia/Kolkata")
        page = context.new_page()
        index = 0
        go()
        page.screenshot(path=str(OUT / "dashboard.png"), full_page=True)
        origin = monotonic()
        show("Kitchen watch", "Twelve simulated outlets feed this dashboard. We’ll investigate a failed Mumbai order and a slow Hyderabad response using their request IDs.")
        focus(page.locator(".stats"))
        show("Five-minute window", "The top line combines all outlets. Sales count successful order requests only. Payments and dispatch updates never add the same money again.")
        focus(page.get_by_text("Lucknow", exact=False).last)
        show("The outlet list", "Each row shows traffic, the share of server errors and p95 latency. The amounts use Indian digit grouping and rupees. Times use IST.")
        go()
        page.locator("details summary").first.click()
        show("Mumbai · K03", "The error rule fires when at least 5% of requests return a server error. It waits for 20 observations at that outlet before deciding.")
        focus(page.locator("details").first)
        show("Start with one example", "This alert carries the time it opened and an example request ID. The response guide points to dependency health and recent releases.")
        page.locator("details").first.locator("a.mono").click()
        show("Trace the failure", "The linked request returned HTTP 503. Its outlet, duration, operation and amount let us compare this failure with other orders.")
        focus(page.locator("pre"))
        show("Structured logging", "The same ID appears in the JSON event on standard output. The collector accepts a fixed list of fields, keeping customer and payment details out.")
        go("/?outlet=K03")
        show("Check the pattern", "Mumbai’s request table contains both successful and failed orders. Several 503 responses at one outlet narrow the investigation.")
        focus(page.locator("tbody tr").nth(10))
        show("Inspect neighbouring orders", "Compare the timestamps and durations. A fast error points to a different investigation from a request that spends seconds waiting.")
        go()
        page.locator("details summary").nth(1).click()
        show("Hyderabad · K09", "The second alert tracks the slow end of the response-time distribution. Its threshold is a p95 above 1,200 milliseconds.")
        page.locator("details").nth(1).locator("a.mono").click()
        show("Slow but successful", "This order returned HTTP 201 and still took 1,860 milliseconds. Counting errors alone would have missed it.")
        go("/?outlet=K09")
        show("Look at the distribution", "Most requests are quicker. Sorting durations and taking the nearest rank at 95% captures the slower requests in this example.")
        go()
        page.locator("input").fill(error_id)
        show("Search by request ID", "Paste an ID from the logs into the search box. The local store keeps observations for 24 hours, beyond the dashboard’s five-minute window.")
        page.get_by_role("button", name="Search").click()
        show("Match the evidence", "The lookup returns the original Mumbai event. Sending an identical observation again with this ID would leave the request count unchanged.")
        go("/?history=1")
        show("Incident timeline", "The evaluator runs every five seconds. It records an opening or recovery once per transition, so repeated evaluations do not flood the history.")
        item = read("/alerts")["history"][0]
        exhibit("Alert transition", json.dumps(item, indent=2, ensure_ascii=False))
        show("Machine-readable alerts", "The alerts endpoint returns active incidents and recent transitions. A log forwarder can route these records to the on-call team.")
        exhibit("Request lookup", json.dumps(read("/request?id=" + slow_id), indent=2, ensure_ascii=False))
        show("Units and timestamps", "The raw fields keep milliseconds and paise as integers. Display fields show the local time, Indian grouping and the rupee amount.")
        exhibit("Container checks", (OUT / "deployment.txt").read_text())
        show("Deployment evidence", "These checks ran against the Docker container. They verify readiness, the 12 outlet rows, both active rules and the two linked requests.")
        tests = (OUT / "tests.txt").read_text().splitlines()
        exhibit("Automated tests", "\n".join([line.split(' (')[0] for line in tests if line.startswith("test_")][:10] + tests[-3:]))
        show("Boundary tests", "The suite checks the five percent boundary, the minimum sample count, Indian formatting and the instant the date changes in India.")
        exhibit("Automated tests", "\n".join([line.split(' (')[0] for line in tests if line.startswith("test_")][10:] + tests[-3:]))
        show("Recovery and retries", "Other tests check concurrent duplicate submissions, recovery after a quiet period and whether a stale evaluator fails its readiness check.")
        guide = Path("docs/RUNBOOK.md").read_text()
        exhibit("When orders fail", guide.split("## Server errors")[1].split("## Slow responses")[0].strip())
        show("On-call response", "Compare other outlets and check the upstream service before changing a release. Use the affected operation and first failure time to guide the response.")
        exhibit("When orders slow down", guide.split("## Slow responses")[1].split("Treat the simulator")[0].strip())
        show("Latency response", "Check the queue and dependency timings. If a new release is responsible, return to the previous working version and recheck the next window.")
        rollback = Path("docs/DEPLOYMENT.md").read_text().split("## Rollback drill")[1].split("The CI job")[0]
        exhibit("Rollback drill", rollback.strip())
        show("Restore safely", "Preserve the data volume and the previous image tag. After rollback, check readiness and replay a known test event twice to verify deduplication.")
        go("/?history=1")
        show("What counts as recovery?", "A full fresh sample must come back within the threshold. If traffic dries up, an open incident stays open and the dashboard flags low data.")
        go()
        show("Project review", "The two faults here are deliberate. The repository includes the simulator, deployment checks, alert runbook and a Windows launcher for repeating the exercise.")
        assert index == 25
        page.wait_for_timeout(600)
        video = page.video
        context.close()
        source = video.path()
        browser.close()
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(source), "-vf",
                    "fps=12,tpad=stop_mode=clone:stop_duration=3", "-t", "300", "-c:v", "libx264",
                    "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                    str(OUT / "kitchen-watch.mp4")], check=True)
