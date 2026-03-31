# LinkHarbor

Personal archive inbox for capturing links from a WeChat service account and reading them offline.

## Setup

```bash
~/.local/bin/uv sync --extra dev
~/.local/bin/uv run playwright install chromium
```

## Run

Start the web app:

```bash
~/.local/bin/uv run uvicorn --app-dir src linkharbor.main:app --reload
```

Start the polling worker in a second terminal:

```bash
PYTHONPATH=src ~/.local/bin/uv run python -m linkharbor.worker
```

## Docker Deploy

This repository also supports a local Docker Compose deployment with Cloudflare Tunnel.

Deployment shape:

- local reader on `http://127.0.0.1:8000`
- public callback on `https://wechat.yinyanbo.eu.org/wechat/callback`
- non-callback public paths return `404`

### 1. Prepare Cloudflare Tunnel

- If you run `cloudflared` on the host, point it to `http://127.0.0.1:8000`
- If you prefer the containerized tunnel, create a named tunnel in Cloudflare Zero Trust
- Bind hostname `wechat.yinyanbo.eu.org`
- Only for the containerized tunnel, copy the tunnel token into `.env` as `TUNNEL_TOKEN`

### 2. Prepare Environment

Start from `.env.example` and ensure these values exist:

```bash
LINKHARBOR_WECHAT_TOKEN=replace-me
LINKHARBOR_ALLOWED_SENDER_IDS=["sender-123"]
LINKHARBOR_WECHAT_ARTICLE_CREDENTIALS={"cookie":"foo=bar; baz=qux","user_agent":"Mozilla/5.0"}
LINKHARBOR_SQLITE_PATH=/data/linkharbor.db
LINKHARBOR_ARCHIVE_ROOT=/data/archive
LINKHARBOR_DATA_DIR=/data
LINKHARBOR_WORKER_POLL_INTERVAL_SECONDS=5
TUNNEL_TOKEN=replace-with-cloudflare-tunnel-token
```

`TUNNEL_TOKEN` is optional when you manage `cloudflared` on the host instead of in Docker.

### 3. Start the Stack

```bash
docker compose up -d --build app worker
```

This starts by default:

- `app` for FastAPI
- `worker` for capture polling

If you want the tunnel in Docker instead of on the host:

```bash
docker compose --profile tunnel up -d cloudflared
```

### 4. Verify Access

- local reader: `http://127.0.0.1:8000`
- public callback: `https://wechat.yinyanbo.eu.org/wechat/callback`
- expected public behavior for non-callback paths: `404`

## WeChat callback configuration

Set these environment variables in `.env`:

```bash
LINKHARBOR_WECHAT_TOKEN=replace-me
LINKHARBOR_WECHAT_APP_ID=
LINKHARBOR_WECHAT_ENCODING_AES_KEY=
LINKHARBOR_WECHAT_ARTICLE_CREDENTIALS=
LINKHARBOR_ALLOWED_SENDER_IDS=["sender-123"]
LINKHARBOR_WORKER_POLL_INTERVAL_SECONDS=5
```

`LINKHARBOR_WECHAT_APP_ID` and `LINKHARBOR_WECHAT_ENCODING_AES_KEY` are optional for plaintext mode. Set them only when the WeChat callback is configured for compatibility mode or safe mode.

`LINKHARBOR_WECHAT_ARTICLE_CREDENTIALS` is optional. Use it only if `mp.weixin.qq.com` article pages are being archived as verification pages instead of real article content.

Credential behavior:

- LinkHarbor only uses these credentials when anonymous fetch of a WeChat article returns a block or verification page
- The first phase is manual: LinkHarbor does not capture these credentials for you
- Keep the cookie local and treat it as a secret
- If credentials are missing or expired, the capture is kept as `partial_success` with WeChat-specific metadata explaining the reason

Configure the WeChat service account callback URL to point at:

```text
https://<your-public-host>/wechat/callback
```

Current callback support:

- plaintext mode: supported
- compatibility mode: supported for inbound delivery
- safe mode: supported for inbound delivery
- encrypted passive replies: not implemented

## Archive outputs

Captured content is stored under `data/archive/<year>/<month>/<entry-id>/` and currently includes:

- `page.html`
- `rendered.html` when browser fallback is used
- `meta.json`
- `readable.html`
- `content.md`
- `assets/`
