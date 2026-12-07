# Deployment and rollback

The repository ships a single-node collector. For a staging trial or a small private installation, use one process on a local, persistent SQLite volume. The included HTTP server belongs behind a TLS reverse proxy with access restrictions, request limits and timeouts. Keep the published port on loopback. Give the operator role to trusted staff only. This version shares one credential between readers and writers.

## Configuration

| Environment variable | Purpose |
| --- | --- |
| KITCHEN_HOST | Defaults to 127.0.0.1. The container listens on its internal interfaces. |
| KITCHEN_PORT | Defaults to 8080. |
| KITCHEN_DB | Path to the SQLite file. The image uses /data/kitchen.sqlite3. |
| KITCHEN_TOKEN | Required outside demo mode. Use a high-entropy random ASCII value of at least 24 characters. |

Inject KITCHEN_TOKEN from a secret manager at runtime. Use the same environment variable with Docker's -e option to avoid putting a value on the command line. Rotate by restarting with a fresh value and updating clients. Exclude passwords, customer fields and payment credentials from events and IDs. Do not reuse the demo volume for real traffic.

## Release

From a clean checkout on a Docker host with KITCHEN_TOKEN already injected, run the following shell commands.

```sh
export VERSION=$(git rev-parse --short HEAD)
docker build -t kitchen-watch:$VERSION .
docker volume create kitchen-data
docker run -d --name kitchen --restart unless-stopped -p 127.0.0.1:8080:8080 \
  -e KITCHEN_TOKEN -v kitchen-data:/data kitchen-watch:$VERSION
curl -fsS http://127.0.0.1:8080/healthz
```

Record the image tag and previous working configuration before replacement. Open the dashboard via the private HTTPS address, using username ops and the injected token. Verify event delivery on a staging outlet. Point a log forwarder at container stdout and route alert records by state, outlet and rule. The dashboard and JSON transitions work independently of a paging provider. Use retention and access policies on the external log archive.

## Rollback drill

1. If readiness fails for 20 seconds after deployment, request ingestion fails, or alert counts diverge from source logs, pause the rollout and buffer incoming observations.
2. Stop the new container. Snapshot the stopped data volume including any SQLite WAL files. Retain a pre-release backup for schema changes. Preserve the failed container and its logs under a different name.
3. Start the previous image with the same token and volume, following the release command with the recorded previous tag. If a schema change is incompatible, restore the pre-release snapshot into a separate volume first.
4. Check readiness, submit a known staging event twice with one ID, confirm one record, then resume buffered events with original IDs. Compare the next five-minute window and incident transitions against source logs. Reconcile events lost outside the 24-hour deduplication period separately.

The CI job starts an isolated, disposable Docker deployment on each push and pull request. It runs tests, checks the dashboard and its API, archives evidence and removes the container. Production deployment needs the client's network, credentials, HTTPS proxy and log destination.
