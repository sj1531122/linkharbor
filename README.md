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
~/.local/bin/uv run uvicorn linkharbor.main:app --reload
```

The current worker entrypoint is the `run_next_capture` loop in `src/linkharbor/archive/worker.py`; wire it into a long-running command before production use.

## WeChat callback configuration

Set these environment variables in `.env`:

```bash
LINKHARBOR_WECHAT_TOKEN=replace-me
LINKHARBOR_ALLOWED_SENDER_IDS=["sender-123"]
```

Configure the WeChat service account callback URL to point at:

```text
https://<your-public-host>/wechat/callback
```

## Archive outputs

Captured content is stored under `data/archive/<year>/<month>/<entry-id>/` and currently includes:

- `page.html`
- `rendered.html` when browser fallback is used
- `meta.json`
- `readable.html`
- `content.md`
- `assets/`
