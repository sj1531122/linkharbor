# LinkHarbor Handoff Record

Date: 2026-03-26

## Purpose of This Record

This document is a detailed archive of the LinkHarbor project state at the point where work paused so the project can be resumed quickly later without reconstructing context from chat history.

It captures:

- Why the project exists
- What decisions were made during product scoping
- What has been implemented
- What remains incomplete
- How to run and verify the current build
- Where the code lives and which branch/worktree is active

## Project Identity

- Project name: `LinkHarbor`
- GitHub remote: `git@github.com:sj1531122/linkharbor.git`
- Base branch: `main`
- Active feature branch: `feature/linkharbor-mvp`
- Main repo path: `/home/sylar/Desktop/codex/flowus`
- Active worktree path: `/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp`

## Product Intent

The original broad idea was "something like FlowUs", but the actual core need was narrowed down during discussion.

The user clarified that the most valuable behavior was not a full editor or workspace. The most important capability was:

`send a link into a WeChat intake endpoint -> automatically capture the full content -> store it offline -> read it later inside a personal system`

The product therefore shifted from "FlowUs-like website" to a much narrower MVP:

`WeChat service-account inbox + offline archival pipeline + local reading UI`

## Key Product Decisions Made During the Conversation

### Decisions about scope

- This is a personal-use MVP, not a commercial product.
- The product is not starting as a FlowUs-style block editor.
- AI summarization/tagging was explicitly removed from the MVP scope.
- The priority is archival reliability, not UI breadth.

### Decisions about intake

- The user initially considered a "nearly invisible" personal-WeChat style intake.
- After discussing tradeoffs, the chosen route became the official one: `WeChat service account`.
- The system is intended to receive text messages containing one or more URLs.

### Decisions about storage

- The user wanted both:
  - original-page preservation
  - cleaned readable extraction
- Final storage approach chosen:
  - `SQLite` for metadata and indexing
  - filesystem for archive artifacts
  - `Markdown` export for portability and reading in external tools

### Decisions about content handling

- The system should accept all URLs first.
- If extraction fails, the system should still preserve link + failure record.
- The MVP should prefer "do not lose the link" over "perfect rendering".

### Decisions about environment

- Development is happening on Linux under:
  - `/home/sylar/Desktop/codex/flowus`
- The project uses a git worktree:
  - `.worktrees/linkharbor-mvp`

## Documentation Created During This Session

- Design spec:
  [2026-03-25-wechat-offline-archive-design.md](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/docs/superpowers/specs/2026-03-25-wechat-offline-archive-design.md)
- Implementation plan:
  [2026-03-25-linkharbor-mvp.md](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/docs/superpowers/plans/2026-03-25-linkharbor-mvp.md)

## Git / Branch State

### Worktree list

```text
/home/sylar/Desktop/codex/flowus                            580259d [main]
/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp  cf2ff89 [feature/linkharbor-mvp]
```

### Current branch log

```text
* cf2ff89 (HEAD -> feature/linkharbor-mvp) feat: add local archive reader and retry flow
* 6b79045 feat: generate readable archives and markdown exports
* 5be5c6a feat: add capture worker and raw snapshot pipeline
* 6c25e87 feat: normalize urls and reuse archived entries
* 905ad9c feat: ingest wechat callback messages
* 77a5f03 feat: add storage bootstrap and schema
* 196eb63 chore: bootstrap linkharbor app
* 580259d (main) chore: initialize repository baseline
```

### Working tree status at archive time

- `feature/linkharbor-mvp` was clean when this record was written.

## What Has Been Implemented

### 1. Project bootstrap

Implemented:

- Python project scaffold via `pyproject.toml`
- dependency lock file `uv.lock`
- base package and app entrypoint
- `README.md`
- repository `.gitignore`

Key files:

- [pyproject.toml](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/pyproject.toml)
- [README.md](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/README.md)
- [main.py](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/src/linkharbor/main.py)

### 2. Config, database, and schema

Implemented:

- runtime settings
- SQLite bootstrap
- SQLAlchemy schema for:
  - `message_receipts`
  - `entries`
  - `captures`
  - `assets`
  - `message_links`

Key files:

- [config.py](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/src/linkharbor/config.py)
- [db.py](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/src/linkharbor/db.py)
- [models.py](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/src/linkharbor/models.py)

### 3. WeChat intake callback

Implemented:

- `GET /wechat/callback` verification endpoint
- XML parsing for WeChat text messages
- sender allowlist check
- URL extraction from message text
- receipt persistence
- pending capture creation

Key files:

- [routes.py](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/src/linkharbor/intake/routes.py)
- [service.py](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/src/linkharbor/intake/service.py)
- [parser.py](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/src/linkharbor/intake/parser.py)
- [signature.py](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/src/linkharbor/intake/signature.py)

### 4. URL normalization and dedupe

Implemented:

- strip tracking parameters like `utm_*`
- keep semantically meaningful query params
- reuse existing `Entry`
- avoid duplicate `Capture` creation when an entry already has active or successful capture state

Key file:

- [normalize.py](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/src/linkharbor/archive/normalize.py)

### 5. Snapshot pipeline

Implemented:

- static fetch via `httpx`
- browser-render fallback via `Playwright`
- raw HTML persistence
- metadata persistence
- single-step worker entrypoint `run_next_capture(...)`

Key files:

- [fetcher.py](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/src/linkharbor/archive/fetcher.py)
- [storage.py](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/src/linkharbor/archive/storage.py)
- [worker.py](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/src/linkharbor/archive/worker.py)

### 6. Readable extraction and Markdown export

Implemented:

- readable HTML extraction
- fallback strategy if extraction returns empty image content
- image downloading into `assets/`
- local image path rewrite
- Markdown export with frontmatter-like metadata block

Key file:

- [extractor.py](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/src/linkharbor/archive/extractor.py)

### 7. Local reading UI

Implemented:

- archive list page `/`
- failed page `/failed`
- entry detail page `/entries/{entry_id}`
- retry route `/entries/{entry_id}/retry`
- simple Jinja templates and CSS

Key files:

- [routes.py](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/src/linkharbor/web/routes.py)
- [layout.html](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/src/linkharbor/templates/layout.html)
- [index.html](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/src/linkharbor/templates/index.html)
- [entry_detail.html](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/src/linkharbor/templates/entry_detail.html)
- [app.css](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/src/linkharbor/static/app.css)

## Current File Map

### Main application entrypoints

- [main.py](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/src/linkharbor/main.py)
- [config.py](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/src/linkharbor/config.py)
- [db.py](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/src/linkharbor/db.py)
- [models.py](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/src/linkharbor/models.py)

### Intake

- [intake/routes.py](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/src/linkharbor/intake/routes.py)
- [intake/service.py](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/src/linkharbor/intake/service.py)
- [intake/parser.py](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/src/linkharbor/intake/parser.py)
- [intake/signature.py](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/src/linkharbor/intake/signature.py)

### Archive

- [archive/normalize.py](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/src/linkharbor/archive/normalize.py)
- [archive/storage.py](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/src/linkharbor/archive/storage.py)
- [archive/fetcher.py](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/src/linkharbor/archive/fetcher.py)
- [archive/extractor.py](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/src/linkharbor/archive/extractor.py)
- [archive/worker.py](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/src/linkharbor/archive/worker.py)

### Reader UI

- [web/routes.py](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/src/linkharbor/web/routes.py)
- [templates/layout.html](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/src/linkharbor/templates/layout.html)
- [templates/index.html](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/src/linkharbor/templates/index.html)
- [templates/entry_detail.html](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/src/linkharbor/templates/entry_detail.html)
- [static/app.css](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/src/linkharbor/static/app.css)

### Tests

- [test_health.py](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/tests/test_health.py)
- [test_bootstrap.py](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/tests/test_bootstrap.py)
- [test_wechat_callback.py](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/tests/intake/test_wechat_callback.py)
- [test_dedupe.py](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/tests/archive/test_dedupe.py)
- [test_fetcher.py](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/tests/archive/test_fetcher.py)
- [test_extractor.py](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/tests/archive/test_extractor.py)
- [test_reader.py](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/tests/web/test_reader.py)
- [conftest.py](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/tests/conftest.py)

## Verification Evidence

Fresh verification was run before writing this archive record.

Command:

```bash
~/.local/bin/uv run pytest -v
```

Result:

```text
16 passed in 0.78s
```

## How to Run the Current Build

From:

`/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp`

### Install / sync

```bash
~/.local/bin/uv sync --extra dev
~/.local/bin/uv run playwright install chromium
```

### Start the app

```bash
~/.local/bin/uv run uvicorn linkharbor.main:app --reload
```

### Default data locations

- SQLite: `data/linkharbor.db`
- Archive root: `data/archive`

### Minimum environment variables

In `.env`:

```bash
LINKHARBOR_WECHAT_TOKEN=test-token
LINKHARBOR_ALLOWED_SENDER_IDS=["sender-123"]
```

## Manual Verification Path

### Health endpoint

```bash
curl http://127.0.0.1:8000/health
```

Expected:

```json
{"status":"ok"}
```

### WeChat callback verification

Compute signature:

```bash
python3 - <<'PY'
import hashlib
token="test-token"
timestamp="1711111111"
nonce="nonce-1"
payload="".join(sorted([token, timestamp, nonce]))
print(hashlib.sha1(payload.encode()).hexdigest())
PY
```

Call:

```bash
curl "http://127.0.0.1:8000/wechat/callback?signature=<sha1>&timestamp=1711111111&nonce=nonce-1&echostr=hello-wechat"
```

Expected:

```text
hello-wechat
```

### Simulate incoming message

```bash
curl -X POST "http://127.0.0.1:8000/wechat/callback" \
  -H "content-type: application/xml" \
  --data-binary @tests/fixtures/wechat_message.xml
```

Expected:

```text
success
```

### Process one pending capture

```bash
~/.local/bin/uv run python - <<'PY'
from sqlalchemy.orm import Session
from linkharbor.config import Settings
from linkharbor.db import get_engine
from linkharbor.archive.worker import run_next_capture

settings = Settings()
with Session(get_engine(settings)) as session:
    result = run_next_capture(session, settings.archive_root)
    print(result.status if result else "no-pending-capture")
PY
```

### Reader UI

Open:

- `http://127.0.0.1:8000/`
- `http://127.0.0.1:8000/failed`
- `http://127.0.0.1:8000/entries/<entry-id>`

## Known Limitations at Pause Time

These are important. The build passes tests, but several items are still intentionally incomplete or thin:

### 1. POST callback signature verification is not implemented

`GET /wechat/callback` verifies signature. `POST /wechat/callback` currently does not.

This is acceptable for current local development and tests, but it must be fixed before real public deployment.

Relevant file:

- [intake/routes.py](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/src/linkharbor/intake/routes.py)

### 2. No long-running worker command exists yet

The worker exists only as the function:

- [run_next_capture(...)](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/src/linkharbor/archive/worker.py)

There is no CLI entrypoint or daemon loop. Manual invocation is currently required.

### 3. Reader UI is intentionally minimal

The reader is functional but thin:

- no search box
- no real tab switching logic
- no asset browsing UI
- no rich metadata presentation

### 4. Archive fidelity is still basic

The snapshot pipeline is enough for the current MVP tests, but not production-grade:

- no MHTML persistence
- no PDF export
- no per-site extraction rules
- no canonical URL discovery beyond basic normalization

### 5. No deployment automation

There is no systemd service, Dockerfile, nginx config, or environment provisioning yet.

### 6. Database schema is MVP-level

The schema works for the implemented tests and flows, but it does not yet include:

- migration tooling
- richer indexing
- source metadata normalization
- capture history querying ergonomics

## Recommended Next Steps

If resuming work, the most defensible order is:

1. Add POST callback signature verification and reject invalid requests.
2. Add a real worker entrypoint or background polling loop.
3. Improve manual verification by adding a seed/demo command.
4. Harden archive persistence:
   - richer `meta.json`
   - capture timestamps
   - better snapshot/render separation
5. Improve reader ergonomics:
   - visible status badges
   - source filtering
   - basic search
6. Add deployment scaffolding for one real server.

## Suggested Resume Checklist

When restarting this project later:

1. Go to:
   `/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp`
2. Confirm branch:
   `git branch --show-current`
3. Pull up this file:
   [2026-03-26-linkharbor-handoff.md](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/docs/superpowers/handoffs/2026-03-26-linkharbor-handoff.md)
4. Re-read:
   [2026-03-25-wechat-offline-archive-design.md](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/docs/superpowers/specs/2026-03-25-wechat-offline-archive-design.md)
5. Re-read:
   [2026-03-25-linkharbor-mvp.md](/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp/docs/superpowers/plans/2026-03-25-linkharbor-mvp.md)
6. Sync environment:
   `~/.local/bin/uv sync --extra dev`
7. Re-run verification:
   `~/.local/bin/uv run pytest -v`
8. Resume from the first incomplete hardening task:
   `POST callback verification`

## Short Resume Summary

If someone only has 30 seconds:

- LinkHarbor is a WeChat service-account link inbox that captures pages offline and serves them through a local reader.
- The working branch is `feature/linkharbor-mvp`.
- The active code is in `/home/sylar/Desktop/codex/flowus/.worktrees/linkharbor-mvp`.
- Tests currently pass: `16 passed`.
- Biggest missing production piece: `POST /wechat/callback` verification and a real worker process.
