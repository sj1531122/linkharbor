# LinkHarbor Docker + Cloudflare Tunnel Deployment Design

Date: 2026-03-31

## Summary

Deploy LinkHarbor on the local machine with Docker Compose and expose only the WeChat callback endpoint through Cloudflare Tunnel.

Target topology:

`WeChat -> https://wechat.yinyanbo.eu.org/wechat/callback -> cloudflared -> app`

Local reader access remains:

`browser on host -> http://127.0.0.1:8000`

This design keeps the reader private while allowing the official WeChat service account callback to reach the application.

## Goals

- Run LinkHarbor as containers on the local machine
- Keep SQLite and archive artifacts persisted on the host filesystem
- Expose only the callback endpoint publicly
- Keep the local reader available only through `127.0.0.1:8000`
- Use a stable named Cloudflare Tunnel hostname:
  `wechat.yinyanbo.eu.org`

## Non-Goals

- No VPS deployment in this iteration
- No public reader UI
- No China mainland network optimization or ICP workflow
- No automated TLS or reverse-proxy management outside Cloudflare Tunnel
- No multi-node or high-availability setup

## Constraints

- The user wants Docker-based deployment
- The local machine will host the app and the archive data
- The callback domain for testing is fixed as:
  `wechat.yinyanbo.eu.org`
- The host already uses local port `8000` for reader access and wants to keep it
- Public exposure must be minimized to the WeChat callback path only

## Architecture

### Services

The deployment uses three containers:

1. `app`
   - Runs FastAPI
   - Serves WeChat callback routes and the reader
   - Binds to host `127.0.0.1:8000`

2. `worker`
   - Runs the existing polling worker
   - Shares the same persistent data volume as `app`
   - Has no published host port

3. `cloudflared`
   - Runs a named Cloudflare Tunnel
   - Publishes only the callback path to `app:8000`

### Data Persistence

Use one host-mounted data directory, for example `./data`, mounted into both `app` and `worker` at `/data`.

Inside containers:

- SQLite: `/data/linkharbor.db`
- Archive root: `/data/archive`

This keeps both index data and offline artifacts persistent across restarts and available to both application processes.

## Networking

### Local Access

`app` publishes:

- `127.0.0.1:8000:8000`

This keeps the reader local-only and avoids exposing it on the LAN or the public internet.

### Public Access

Cloudflare Tunnel routes:

- Hostname: `wechat.yinyanbo.eu.org`
- Path: `/wechat/callback`
- Target service: `http://app:8000`

All other requests on that hostname return `404`.

This ensures:

- WeChat callback verification and message delivery can succeed
- Public users cannot browse the local reader through the same hostname

## Cloudflare Tunnel Design

Use a named tunnel, not a temporary tunnel.

Recommended runtime model:

- Create the tunnel in Cloudflare Zero Trust
- Bind hostname `wechat.yinyanbo.eu.org`
- Run the `cloudflared` container with a `TUNNEL_TOKEN`

The container config should define ingress rules in this order:

1. `hostname: wechat.yinyanbo.eu.org`, `path: /wechat/callback`, `service: http://app:8000`
2. fallback `http_status:404`

Using the token-based run mode reduces local credential file handling and is simpler for a single-host test deployment.

## Container Build Design

### Application Image

Use one shared application image for both `app` and `worker`.

The image must include:

- Python dependencies from `uv`
- Playwright Chromium runtime and Linux libraries required by Chromium
- Source code under the existing `src/` layout

Runtime commands:

- `app`: `uvicorn --app-dir src linkharbor.main:app --host 0.0.0.0 --port 8000`
- `worker`: `PYTHONPATH=src python -m linkharbor.worker`

### Compose Layout

`docker-compose.yml` should define:

- `app`
- `worker`
- `cloudflared`

Shared concerns:

- a shared bind mount for `/data`
- restart policy suitable for local testing, such as `unless-stopped`
- `.env`-driven configuration for WeChat token, allowed sender IDs, poll interval, and tunnel token

## Environment Variables

The deployment should document at least:

- `LINKHARBOR_SQLITE_PATH=/data/linkharbor.db`
- `LINKHARBOR_ARCHIVE_ROOT=/data/archive`
- `LINKHARBOR_WECHAT_TOKEN=...`
- `LINKHARBOR_ALLOWED_SENDER_IDS=[...]`
- `LINKHARBOR_WORKER_POLL_INTERVAL_SECONDS=5`
- `TUNNEL_TOKEN=...`

Optional local operator settings may include:

- host data directory
- compose project name

## Security Posture

This design intentionally limits public surface area:

- Reader remains local-only on `127.0.0.1:8000`
- Public hostname only forwards `/wechat/callback`
- Non-callback requests receive `404`

Residual risk remains:

- anyone who knows the callback URL can reach the endpoint
- correctness still relies on WeChat signature verification in the application
- the local machine and Cloudflare Tunnel must stay online for callback delivery

These risks are acceptable for a personal-use MVP test deployment.

## Operational Notes

- The local machine must remain online for WeChat delivery to work
- Cloudflare Tunnel must reconnect automatically after restarts
- The user should back up `./data/`
- Playwright/Chromium makes the image heavier, which is expected for this project

## Validation Plan

After implementation, verify:

1. `docker compose up -d` starts all three services
2. local reader is reachable at `http://127.0.0.1:8000`
3. public `/wechat/callback` responds through `wechat.yinyanbo.eu.org`
4. non-callback public paths return `404`
5. the worker can process pending captures and write into the shared data volume
