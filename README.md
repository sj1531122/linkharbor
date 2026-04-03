# LinkHarbor

LinkHarbor is a personal link archive inbox centered on WeChat service account intake, offline reading, and durable media storage.

## Implemented capabilities

- Verifies WeChat service account callbacks at `/wechat/callback`
- Accepts plaintext callbacks and inbound AES callbacks for compatibility mode / safe mode
- Restricts ingestion to allowlisted sender OpenIDs
- Ingests text messages, extracts URLs, normalizes them, deduplicates them, and queues capture jobs
- Archives each entry into raw HTML, readable HTML, Markdown, metadata, and localized assets
- Handles `mp.weixin.qq.com` article links, including both long-form URLs and short `/s/<token>` links
- Retries blocked WeChat article fetches with manually supplied cookie and user-agent credentials when configured
- Marks blocked-but-partially-captured jobs as `partial_success` with WeChat-specific metadata
- Provides a local reader UI with archive list, failed list, retry action, and entry detail pages
- Renders entry details with a polished Readable view plus collapsible Snapshot, Markdown, and Metadata sections
- Serves archived media through stable LinkHarbor routes such as `/media/<entry-id>/<asset-name>`
- Replicates media to S3-compatible storage and Telegram in the background
- Repairs missing local media from remote replicas when possible

## Reader and archive flow

1. A WeChat text message arrives at `/wechat/callback`.
2. LinkHarbor verifies the callback signature, optionally decrypts AES payloads, and rejects unknown senders.
3. URLs are extracted, normalized, deduplicated, and stored as pending captures.
4. The worker fetches each page, snapshots it, extracts readable content and Markdown, and localizes assets.
5. The web UI serves:
   - `/` for archived entries
   - `/failed` for failed entries with retry support
   - `/entries/<id>` for the reader view
   - `/media/<entry-id>/<asset-name>` for stable media access

The worker always prioritizes capture jobs first. When idle, it syncs pending media replicas and repairs missing local files from S3 or Telegram replicas.

## Local development

Requirements:

- Python 3.11+
- `uv`
- Playwright Chromium for browser fallback

Install dependencies:

```bash
cp .env.example .env
~/.local/bin/uv sync --extra dev
~/.local/bin/uv run playwright install chromium
```

For local runs, keep the default storage paths from `.env.example`:

```bash
LINKHARBOR_SQLITE_PATH=data/linkharbor.db
LINKHARBOR_ARCHIVE_ROOT=data/archive
LINKHARBOR_DATA_DIR=data
```

Start the web app:

```bash
~/.local/bin/uv run uvicorn --app-dir src linkharbor.main:app --reload
```

Start the worker in a second terminal:

```bash
PYTHONPATH=src ~/.local/bin/uv run python -m linkharbor.worker
```

Local reader address:

- `http://127.0.0.1:8000`

### Admin management

The admin surface is intended for local or intranet only use in version one.

Add these variables to `.env`:

```bash
LINKHARBOR_ADMIN_USERNAME=admin
LINKHARBOR_ADMIN_PASSWORD_HASH='pbkdf2_sha256$600000$replace-with-generated-salt$replace-with-generated-digest'
LINKHARBOR_ADMIN_SESSION_SECRET=replace-with-random-session-secret
```

Wrap the admin password hash in single quotes inside `.env` files.
This prevents Docker Compose from treating the `$salt` and `$digest` segments as variable interpolation.

Generate `LINKHARBOR_ADMIN_PASSWORD_HASH` with:

```bash
python - <<'PY'
import base64
import hashlib
import secrets

password = "replace-me".encode("utf-8")
salt = secrets.token_bytes(16)
digest = hashlib.pbkdf2_hmac("sha256", password, salt, 600000)
print(
    "pbkdf2_sha256$600000$"
    + base64.urlsafe_b64encode(salt).decode().rstrip("=")
    + "$"
    + base64.urlsafe_b64encode(digest).decode().rstrip("=")
)
PY
```

Admin login URL:

- `http://127.0.0.1:8000/admin/login`

## Docker deployment

Default Docker deployment starts only the app and worker. `cloudflared` is optional and is not started unless you explicitly enable the `tunnel` profile.

For the maintained end-to-end deployment runbook, see `docs/deployment.md`.

Deployment shape:

- local reader on `http://127.0.0.1:8000`
- public callback on `https://wechat.yinyanbo.eu.org/wechat/callback`
- non-callback public paths return `404`

### 1. Prepare `.env`

Start from `.env.example` and fill at least the WeChat basics:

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

Docker compose overrides these storage paths to `/data` inside the container.

Notes:

- `LINKHARBOR_WECHAT_APP_ID` and `LINKHARBOR_WECHAT_ENCODING_AES_KEY` are optional for plaintext mode
- set both of them when the WeChat callback uses compatibility mode or safe mode
- `LINKHARBOR_WECHAT_ARTICLE_CREDENTIALS` is optional and is only used when WeChat article fetches are blocked anonymously
- wrap `LINKHARBOR_ADMIN_PASSWORD_HASH` in single quotes when storing it in `.env`
- keep the admin surface local or intranet only unless you add additional network hardening
- `TUNNEL_TOKEN` is optional if you run `cloudflared` on the host instead of in Docker

### 2. Start app and worker

```bash
docker compose up -d --build app worker
```

This starts:

- `app` for FastAPI
- `worker` for capture polling and media sync

### 3. Expose only the callback path

Recommended: run `cloudflared` on the host and point it at `http://127.0.0.1:8000`.

If you prefer the tunnel in Docker:

```bash
docker compose --profile tunnel up -d cloudflared
```

The checked-in tunnel config only exposes `https://wechat.yinyanbo.eu.org/wechat/callback` and returns `404` for all other public paths.

### 4. Verify deployment

- local reader: `http://127.0.0.1:8000`
- public callback: `https://wechat.yinyanbo.eu.org/wechat/callback`
- expected public behavior for non-callback paths: `404`

## WeChat callback configuration

Configure your WeChat service account server URL as:

```text
https://<your-public-host>/wechat/callback
```

Current callback support:

- plaintext mode: supported
- compatibility mode inbound delivery: supported
- safe mode inbound delivery: supported
- encrypted passive replies: not implemented

Behavior notes:

- only text messages are ingested
- only senders in `LINKHARBOR_ALLOWED_SENDER_IDS` are accepted
- invalid signatures return `403`
- malformed payloads return `400`
- non-text messages are ignored

## WeChat article capture behavior

WeChat articles are treated specially because `mp.weixin.qq.com` may return verification pages or blocked content.

Current behavior:

- detects both `https://mp.weixin.qq.com/s?...` and `https://mp.weixin.qq.com/s/<token>` article URLs
- first tries anonymous fetch
- if the returned HTML looks like a WeChat block / verification page and credentials are configured, retries with the configured cookie and user-agent
- if retry succeeds, capture remains `success` and metadata records `wechat_fetch_reason=credential_retry_succeeded`
- if credentials are missing or retry is still blocked, capture becomes `partial_success` with diagnostic metadata such as `missing_credentials` or `blocked_after_retry`

This lets the archive stay usable while making fetch failures visible in metadata instead of silently pretending success.

## Media storage and repair

Archived images are served through LinkHarbor-owned URLs:

- preferred stable route: `/media/<entry-id>/<asset-name>`
- compatibility route: `/archive/<entry-id>/assets/...`

Read behavior:

- serve the local archived file when it exists
- redirect to the configured S3-compatible public URL when the local file is missing but an S3 replica is ready
- if only a Telegram replica exists, download it back into the local archive and then serve the restored local file

### S3-compatible storage

Use these settings for Cloudflare R2 or another S3-compatible backend:

```bash
LINKHARBOR_MEDIA_S3_ENABLED=true
LINKHARBOR_MEDIA_S3_ENDPOINT=https://<account-id>.r2.cloudflarestorage.com
LINKHARBOR_MEDIA_S3_BUCKET=archive-assets
LINKHARBOR_MEDIA_S3_ACCESS_KEY_ID=replace-me
LINKHARBOR_MEDIA_S3_SECRET_ACCESS_KEY=replace-me
LINKHARBOR_MEDIA_S3_PUBLIC_BASE_URL=https://cdn.example.com
```

Notes:

- `LINKHARBOR_MEDIA_S3_PUBLIC_BASE_URL` should point at your own public asset hostname or bucket domain
- if that public base URL is configured, LinkHarbor redirects missing local media to your controlled asset URL
- if it is omitted, the backend can still resolve a signed S3 URL when supported

### Telegram backup

Telegram is supported as a secondary backup and recovery source, not as the frontend serving layer.

```bash
LINKHARBOR_MEDIA_TELEGRAM_ENABLED=true
LINKHARBOR_MEDIA_TELEGRAM_BOT_TOKEN=replace-me
LINKHARBOR_MEDIA_TELEGRAM_CHAT_ID=-1001234567890
```

Notes:

- use a bot that can post documents into your archive channel or supergroup
- LinkHarbor stores Telegram `message_id`, `file_id`, and `file_unique_id`
- the web UI never exposes raw Telegram file URLs

## Archive outputs

Captured files are stored under `data/archive/<year>/<month>/<entry-id>/` and can include:

- `page.html`
- `rendered.html` when browser fallback is used
- `meta.json`
- `readable.html`
- `content.md`
- `assets/`

The database also tracks logical assets plus per-backend replica records, so capture, serving, replication, and repair can evolve independently of the on-disk archive layout.

## Testing

Run the automated test suite with:

```bash
~/.local/bin/uv run pytest -q
```
