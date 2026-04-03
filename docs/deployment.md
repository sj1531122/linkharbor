# LinkHarbor Deployment Runbook

This runbook is the maintained deployment path for the current repository root.
Use the Docker Compose stack in this checkout. Do not keep a second legacy
stack such as `admin-content-management` running in parallel on the same host.

## Deployment Shape

- `app`: FastAPI web application on `127.0.0.1:8000`
- `worker`: background capture and media sync worker
- `cloudflared`: optional tunnel container for exposing only `/wechat/callback`

Local-only surfaces:

- reader UI: `http://127.0.0.1:8000/`
- failed list: `http://127.0.0.1:8000/failed`
- admin login: `http://127.0.0.1:8000/admin/login`

Public surface:

- WeChat callback only: `https://<your-public-host>/wechat/callback`

## Prerequisites

- Docker Engine with `docker compose`
- writable repository `data/` directory
- free host port `127.0.0.1:8000`
- a completed `.env` file based on `.env.example`

## 1. Prepare `.env`

Start from:

```bash
cp .env.example .env
```

Fill at least these values:

```bash
LINKHARBOR_WECHAT_TOKEN=replace-me
LINKHARBOR_ALLOWED_SENDER_IDS=["sender-123"]
LINKHARBOR_WECHAT_APP_ID=
LINKHARBOR_WECHAT_ENCODING_AES_KEY=
LINKHARBOR_WECHAT_ARTICLE_CREDENTIALS={"cookie":"foo=bar; baz=qux","user_agent":"Mozilla/5.0"}
LINKHARBOR_ADMIN_USERNAME=admin
LINKHARBOR_ADMIN_PASSWORD_HASH='pbkdf2_sha256$600000$replace-with-generated-salt$replace-with-generated-digest'
LINKHARBOR_ADMIN_SESSION_SECRET=replace-with-random-session-secret
LINKHARBOR_SQLITE_PATH=data/linkharbor.db
LINKHARBOR_ARCHIVE_ROOT=data/archive
LINKHARBOR_DATA_DIR=data
LINKHARBOR_WORKER_POLL_INTERVAL_SECONDS=5
TUNNEL_TOKEN=replace-with-cloudflare-tunnel-token
```

Important notes:

- Docker Compose maps the local `./data` directory to `/data` in containers.
- `LINKHARBOR_WECHAT_APP_ID` and `LINKHARBOR_WECHAT_ENCODING_AES_KEY` are optional for plaintext mode.
- Set both WeChat AES values when the service account uses compatibility mode or safe mode.
- `LINKHARBOR_WECHAT_ARTICLE_CREDENTIALS` is optional and only used for blocked WeChat article retries.
- Wrap `LINKHARBOR_ADMIN_PASSWORD_HASH` in single quotes inside `.env`, or Docker Compose will try to interpolate the `$...` segments.
- Keep the admin surface local or intranet only unless you add additional hardening in front of it.

## 2. Start The Stack

Build and start the maintained stack from the repository root:

```bash
docker compose up -d --build app worker
```

Optional tunnel:

```bash
docker compose --profile tunnel up -d cloudflared
```

## 3. Verify The Deployment

Check container state:

```bash
docker compose ps
```

Check local health:

```bash
curl http://127.0.0.1:8000/health
```

Expected response:

```json
{"status":"ok"}
```

Manual page checks:

- `http://127.0.0.1:8000/`
- `http://127.0.0.1:8000/failed`
- `http://127.0.0.1:8000/admin/login`

If `cloudflared` is enabled, verify the public callback path and confirm that
non-callback public paths return `404`.

## 4. Configure WeChat

Set the WeChat service account callback URL to:

```text
https://<your-public-host>/wechat/callback
```

Expected behavior:

- plaintext callbacks: supported
- compatibility mode inbound callbacks: supported
- safe mode inbound callbacks: supported
- encrypted passive replies: not implemented

## 5. Day-2 Operations

Show logs:

```bash
docker compose logs -f app worker
```

Restart after editing `.env`:

```bash
docker compose up -d --force-recreate app worker
```

Rebuild after code changes:

```bash
docker compose up -d --build app worker
```

Stop services:

```bash
docker compose down
```

## Troubleshooting

`/admin/login` loads but credentials do not work:

- confirm `LINKHARBOR_ADMIN_USERNAME` is present in `.env`
- confirm `LINKHARBOR_ADMIN_PASSWORD_HASH` is single-quoted
- recreate containers with `docker compose up -d --force-recreate app worker`

`app` starts but WeChat callbacks fail:

- verify `LINKHARBOR_WECHAT_TOKEN`
- verify `LINKHARBOR_ALLOWED_SENDER_IDS`
- for AES modes, verify `LINKHARBOR_WECHAT_APP_ID` and `LINKHARBOR_WECHAT_ENCODING_AES_KEY`

WeChat article capture returns partial results:

- verify `LINKHARBOR_WECHAT_ARTICLE_CREDENTIALS`
- inspect metadata on the affected entry for `missing_credentials` or `blocked_after_retry`

Port `8000` cannot bind:

- stop the conflicting process or container
- keep only one LinkHarbor stack bound to `127.0.0.1:8000`
