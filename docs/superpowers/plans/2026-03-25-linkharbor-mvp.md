# LinkHarbor MVP Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a personal archive inbox that accepts links sent to a WeChat service account, captures them offline, and serves them back through a local reading app.

**Architecture:** A FastAPI app receives WeChat callbacks, stores receipt records in SQLite, creates pending capture jobs, and runs a local worker that fetches pages, stores archive artifacts on disk, and derives readable HTML plus Markdown exports. The same app serves a thin reader UI over the SQLite index and archive files.

**Tech Stack:** Python 3.11+, FastAPI, SQLAlchemy, SQLite, Playwright, httpx, trafilatura/readability-lxml, Jinja2, pytest, uv

---

## Planned File Structure

- Create: `.gitignore`
  Responsibility: Ignore Python artifacts, local data, Playwright caches, and `.superpowers/`
- Create: `.env.example`
  Responsibility: Document required runtime environment variables
- Create: `README.md`
  Responsibility: Project overview, local setup, WeChat callback setup, and operator runbook
- Create: `pyproject.toml`
  Responsibility: Dependencies, pytest configuration, package metadata
- Create: `src/linkharbor/__init__.py`
  Responsibility: Package marker
- Create: `src/linkharbor/main.py`
  Responsibility: FastAPI app factory, route registration, health endpoint
- Create: `src/linkharbor/config.py`
  Responsibility: Runtime settings, archive paths, sender allowlist
- Create: `src/linkharbor/db.py`
  Responsibility: SQLAlchemy engine/session setup and bootstrap helpers
- Create: `src/linkharbor/models.py`
  Responsibility: SQLite schema for receipts, entries, captures, assets, and receipt-to-entry links
- Create: `src/linkharbor/intake/__init__.py`
  Responsibility: Intake package marker
- Create: `src/linkharbor/intake/signature.py`
  Responsibility: WeChat callback signature verification
- Create: `src/linkharbor/intake/parser.py`
  Responsibility: XML parsing and URL extraction from text payloads
- Create: `src/linkharbor/intake/service.py`
  Responsibility: Persist receipt records and enqueue normalized URLs
- Create: `src/linkharbor/intake/routes.py`
  Responsibility: GET verification route and POST callback route
- Create: `src/linkharbor/archive/__init__.py`
  Responsibility: Archive package marker
- Create: `src/linkharbor/archive/normalize.py`
  Responsibility: URL normalization and dedupe keys
- Create: `src/linkharbor/archive/storage.py`
  Responsibility: Archive directory layout and artifact write helpers
- Create: `src/linkharbor/archive/fetcher.py`
  Responsibility: HTTP fetch, Playwright-render fallback, and raw snapshot persistence
- Create: `src/linkharbor/archive/extractor.py`
  Responsibility: Readable HTML extraction, asset localization, Markdown export
- Create: `src/linkharbor/archive/worker.py`
  Responsibility: Poll pending captures, execute archive pipeline, update status/retry fields
- Create: `src/linkharbor/web/__init__.py`
  Responsibility: Reader package marker
- Create: `src/linkharbor/web/routes.py`
  Responsibility: Archive list, detail, failed-captures, and retry routes
- Create: `src/linkharbor/templates/layout.html`
  Responsibility: Shared page shell
- Create: `src/linkharbor/templates/index.html`
  Responsibility: Archive list and search UI
- Create: `src/linkharbor/templates/entry_detail.html`
  Responsibility: Readable/snapshot/Markdown/metadata tabbed detail UI
- Create: `src/linkharbor/static/app.css`
  Responsibility: Minimal local-reader styles
- Create: `tests/test_health.py`
  Responsibility: App bootstrap smoke test
- Create: `tests/conftest.py`
  Responsibility: Shared pytest fixtures for settings, database sessions, TestClient, and seeded model/service fixtures
- Create: `tests/test_bootstrap.py`
  Responsibility: Storage bootstrap and schema creation tests
- Create: `tests/intake/test_wechat_callback.py`
  Responsibility: Signature verification, sender allowlist, XML parsing, and job creation tests
- Create: `tests/archive/test_dedupe.py`
  Responsibility: URL normalization and entry reuse tests
- Create: `tests/archive/test_fetcher.py`
  Responsibility: Raw fetch and rendered fallback tests
- Create: `tests/archive/test_extractor.py`
  Responsibility: Readable extraction, image localization, and Markdown export tests
- Create: `tests/web/test_reader.py`
  Responsibility: Reader list/detail/retry view tests
- Create: `tests/fixtures/sample_article.html`
  Responsibility: Deterministic article fixture for extraction tests
- Create: `tests/fixtures/wechat_message.xml`
  Responsibility: Deterministic callback payload fixture

## Task 1: Bootstrap Repository and App Skeleton

**Files:**
- Create: `.gitignore`
- Create: `.env.example`
- Create: `README.md`
- Create: `pyproject.toml`
- Create: `src/linkharbor/__init__.py`
- Create: `src/linkharbor/main.py`
- Test: `tests/test_health.py`

- [ ] **Step 1: Initialize the local repository and scaffold the project root**

Run:

```bash
git init
git remote add origin git@github.com:sj1531122/linkharbor.git
mkdir -p src/linkharbor tests
```

Then add baseline files:

```toml
[project]
name = "linkharbor"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
  "fastapi>=0.115",
  "uvicorn[standard]>=0.30",
  "sqlalchemy>=2.0",
  "pydantic-settings>=2.4",
  "httpx>=0.28",
  "playwright>=1.52",
  "trafilatura>=1.9",
  "readability-lxml>=0.8.1",
  "beautifulsoup4>=4.12",
  "markdownify>=0.13",
  "jinja2>=3.1",
]

[project.optional-dependencies]
dev = [
  "pytest>=8.3",
  "pytest-cov>=5.0",
  "pytest-asyncio>=0.24",
  "respx>=0.22",
]

[tool.pytest.ini_options]
pythonpath = ["src"]
```

- [ ] **Step 2: Sync dependencies**

Run: `uv sync --extra dev`
Expected: environment created successfully with no missing dependency errors

- [ ] **Step 3: Write the failing health-check test**

```python
from fastapi.testclient import TestClient

from linkharbor.main import create_app


def test_healthcheck_returns_ok():
    client = TestClient(create_app())
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
```

- [ ] **Step 4: Run the test to verify it fails**

Run: `uv run pytest tests/test_health.py::test_healthcheck_returns_ok -v`
Expected: FAIL with `ModuleNotFoundError` or `ImportError` because the app does not exist yet

- [ ] **Step 5: Write the minimal application skeleton**

```python
from fastapi import FastAPI


def create_app() -> FastAPI:
    app = FastAPI(title="LinkHarbor")

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
```

- [ ] **Step 6: Run the test to verify it passes**

Run: `uv run pytest tests/test_health.py::test_healthcheck_returns_ok -v`
Expected: PASS

- [ ] **Step 7: Commit**

```bash
git add .gitignore .env.example README.md pyproject.toml src/linkharbor/__init__.py src/linkharbor/main.py tests/test_health.py
git commit -m "chore: bootstrap linkharbor app"
```

## Task 2: Add Settings, SQLite Bootstrap, and Archive Schema

**Files:**
- Create: `src/linkharbor/config.py`
- Create: `src/linkharbor/db.py`
- Create: `src/linkharbor/models.py`
- Modify: `src/linkharbor/main.py`
- Create: `tests/conftest.py`
- Test: `tests/test_bootstrap.py`

- [ ] **Step 1: Write the failing storage bootstrap test**

```python
from pathlib import Path

from linkharbor.config import Settings
from linkharbor.db import bootstrap_storage, get_engine
from linkharbor.models import Base


def test_bootstrap_storage_creates_db_archive_and_tables(tmp_path: Path):
    settings = Settings(data_dir=tmp_path, sqlite_path=tmp_path / "linkharbor.db")

    bootstrap_storage(settings)

    assert (tmp_path / "linkharbor.db").exists()
    assert (tmp_path / "archive").is_dir()

    engine = get_engine(settings)
    table_names = set(Base.metadata.tables)
    assert {"message_receipts", "entries", "captures", "assets", "message_links"} <= table_names
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `uv run pytest tests/test_bootstrap.py::test_bootstrap_storage_creates_db_archive_and_tables -v`
Expected: FAIL because settings, database helpers, and models do not exist yet

- [ ] **Step 3: Implement settings and persistence bootstrap**

Use these responsibilities:

```python
# src/linkharbor/config.py
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="LINKHARBOR_", env_file=".env")

    data_dir: Path = Path("data")
    sqlite_path: Path = Path("data/linkharbor.db")
    archive_root: Path = Path("data/archive")
    wechat_token: str = "test-token"
    allowed_sender_ids: list[str] = ["sender-123"]
```

```python
# src/linkharbor/models.py
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass
```

Add SQLAlchemy models:

- `MessageReceipt`
- `Entry`
- `Capture`
- `Asset`
- `MessageLink`

Include:

- primary keys
- created/updated timestamps
- `status` fields on `Entry` and `Capture`
- foreign keys linking receipts, entries, captures, and assets

Implement `bootstrap_storage(settings)` to:

- create `data_dir`
- create `archive_root`
- create all SQLite tables via `Base.metadata.create_all()`

Create `tests/conftest.py` with shared fixtures:

- `settings(tmp_path)` returning a temporary `Settings`
- `session(settings)` opening a SQLite session bound to the temp database
- `test_client(settings)` building `create_app(settings)`

- [ ] **Step 4: Wire bootstrap into app startup**

Update `src/linkharbor/main.py` so `create_app(settings: Settings | None = None)` uses injected settings in tests, falls back to `Settings()` in production, and calls `bootstrap_storage(settings)` on startup.

- [ ] **Step 5: Run the test to verify it passes**

Run: `uv run pytest tests/test_bootstrap.py::test_bootstrap_storage_creates_db_archive_and_tables -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add src/linkharbor/config.py src/linkharbor/db.py src/linkharbor/models.py src/linkharbor/main.py tests/conftest.py tests/test_bootstrap.py
git commit -m "feat: add storage bootstrap and schema"
```

## Task 3: Implement WeChat Callback Verification and Receipt Ingestion

**Files:**
- Create: `src/linkharbor/intake/__init__.py`
- Create: `src/linkharbor/intake/signature.py`
- Create: `src/linkharbor/intake/parser.py`
- Create: `src/linkharbor/intake/service.py`
- Create: `src/linkharbor/intake/routes.py`
- Modify: `src/linkharbor/main.py`
- Test: `tests/intake/test_wechat_callback.py`
- Create: `tests/fixtures/wechat_message.xml`

- [ ] **Step 1: Write the failing callback tests**

Add:

```python
from hashlib import sha1
from pathlib import Path

WECHAT_XML = Path("tests/fixtures/wechat_message.xml").read_text(encoding="utf-8")


def build_wechat_signature(token: str, timestamp: str, nonce: str) -> str:
    payload = "".join(sorted([token, timestamp, nonce]))
    return sha1(payload.encode("utf-8")).hexdigest()


def test_get_callback_verification_returns_echostr(test_client):
    signature = build_wechat_signature("test-token", "1711111111", "nonce-1")
    response = test_client.get(
        "/wechat/callback",
        params={
            "signature": signature,
            "timestamp": "1711111111",
            "nonce": "nonce-1",
            "echostr": "hello-wechat",
        },
    )

    assert response.status_code == 200
    assert response.text == "hello-wechat"


def test_post_callback_from_allowed_sender_creates_pending_jobs(test_client, session):
    response = test_client.post("/wechat/callback", content=WECHAT_XML)

    assert response.status_code == 200
    assert session.query(MessageReceipt).count() == 1
    assert session.query(MessageLink).count() == 2
    assert session.query(Capture).count() == 2
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/intake/test_wechat_callback.py -v`
Expected: FAIL because the callback route and related services do not exist yet

- [ ] **Step 3: Implement signature verification, XML parsing, and URL extraction**

Implement:

- `signature.py`
  - sort `[token, timestamp, nonce]`
  - SHA1 hash
  - compare with provided signature
- `parser.py`
  - parse callback XML
  - extract sender id, message type, content, and timestamp
  - extract URLs from plain text with a compiled regex

Representative parser shape:

```python
def extract_urls(text: str) -> list[str]:
    return URL_PATTERN.findall(text)
```

- [ ] **Step 4: Implement receipt persistence and callback routes**

`service.py` should:

- reject messages from senders not in `allowed_sender_ids`
- store the raw XML and parsed metadata in `MessageReceipt`
- normalize each URL and create one pending `Capture` per URL
- create `MessageLink` rows linking the receipt to normalized URLs

`routes.py` should expose:

- `GET /wechat/callback` for verification
- `POST /wechat/callback` for message receipt

- [ ] **Step 5: Run the tests to verify they pass**

Run: `uv run pytest tests/intake/test_wechat_callback.py -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add src/linkharbor/intake src/linkharbor/main.py tests/intake/test_wechat_callback.py tests/fixtures/wechat_message.xml
git commit -m "feat: ingest wechat callback messages"
```

## Task 4: Add URL Normalization, Entry Reuse, and Pending Capture Creation

**Files:**
- Create: `src/linkharbor/archive/__init__.py`
- Create: `src/linkharbor/archive/normalize.py`
- Modify: `src/linkharbor/intake/service.py`
- Modify: `src/linkharbor/models.py`
- Modify: `tests/conftest.py`
- Test: `tests/archive/test_dedupe.py`

- [ ] **Step 1: Write the failing dedupe tests**

```python
from linkharbor.archive.normalize import normalize_url


def test_normalize_url_strips_tracking_params():
    assert normalize_url("https://example.com/post?utm_source=wx&id=1") == "https://example.com/post?id=1"


def test_second_receipt_reuses_existing_entry(session, intake_service):
    first = intake_service.ingest_urls(["https://example.com/post?id=1"])
    second = intake_service.ingest_urls(["https://example.com/post?id=1&utm_source=wechat"])

    assert session.query(Entry).count() == 1
    assert session.query(Capture).count() == 1
    assert first[0].entry_id == second[0].entry_id
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/archive/test_dedupe.py -v`
Expected: FAIL because normalization and entry reuse are not implemented yet

- [ ] **Step 3: Implement normalization and dedupe keys**

`normalize.py` should:

- lowercase scheme and host
- strip fragment
- remove known tracking params like `utm_*`, `spm`, `from`
- keep semantically meaningful params

Example:

```python
def normalize_url(url: str) -> str:
    parsed = urlsplit(url)
    query_items = [
        (key, value)
        for key, value in parse_qsl(parsed.query, keep_blank_values=True)
        if not key.startswith("utm_") and key not in {"spm", "from"}
    ]
    return urlunsplit(
        (
            parsed.scheme.lower(),
            parsed.netloc.lower(),
            parsed.path or "/",
            urlencode(query_items),
            "",
        )
    )
```

- [ ] **Step 4: Update intake service to reuse existing entries**

Change ingestion flow so it:

- finds or creates an `Entry` by normalized URL
- creates a new `MessageLink` for every receipt occurrence
- creates a pending `Capture` only when the entry has never been successfully or partially captured

Extend `tests/conftest.py` with an `intake_service(session, settings)` fixture that builds the service object against the temporary database.

- [ ] **Step 5: Run the tests to verify they pass**

Run: `uv run pytest tests/archive/test_dedupe.py -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add src/linkharbor/archive/__init__.py src/linkharbor/archive/normalize.py src/linkharbor/intake/service.py src/linkharbor/models.py tests/conftest.py tests/archive/test_dedupe.py
git commit -m "feat: normalize urls and reuse archived entries"
```

## Task 5: Build the Fetcher and Snapshot Persistence Pipeline

**Files:**
- Create: `src/linkharbor/archive/storage.py`
- Create: `src/linkharbor/archive/fetcher.py`
- Create: `src/linkharbor/archive/worker.py`
- Modify: `src/linkharbor/models.py`
- Test: `tests/archive/test_fetcher.py`

- [ ] **Step 1: Install Chromium for Playwright and write the failing fetch tests**

Run: `uv run playwright install chromium`
Expected: browser installed successfully

Then add tests:

```python
def test_fetcher_saves_raw_html_snapshot(tmp_path, respx_mock):
    respx_mock.get("https://example.com/article").respond(200, text="<html><title>A</title><body>Hello</body></html>")

    result = fetch_and_snapshot("https://example.com/article", tmp_path)

    assert result.status == "success"
    assert (tmp_path / "page.html").exists()


def test_fetcher_marks_partial_success_when_http_fails_but_render_succeeds(tmp_path, monkeypatch):
    def fake_static_fetch(*args, **kwargs):
        raise httpx.HTTPError("blocked")

    def fake_render(*args, **kwargs):
        rendered_path = tmp_path / "rendered.html"
        rendered_path.write_text("<html><body>Rendered</body></html>", encoding="utf-8")
        return {"path": rendered_path, "status": "partial_success"}

    monkeypatch.setattr("linkharbor.archive.fetcher.fetch_static_html", fake_static_fetch)
    monkeypatch.setattr("linkharbor.archive.fetcher.render_with_playwright", fake_render)

    result = fetch_and_snapshot("https://example.com/article", tmp_path)

    assert result.status == "partial_success"
    assert (tmp_path / "rendered.html").exists()
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/archive/test_fetcher.py -v`
Expected: FAIL because fetcher and storage helpers do not exist yet

- [ ] **Step 3: Implement archive directory helpers and raw fetch pipeline**

`storage.py` should:

- compute `archive/YYYY/MM/<entry-id>/`
- write text/json/html artifacts
- return deterministic paths for `page.html`, `rendered.html`, and `meta.json`

`fetcher.py` should:

- try `httpx` first
- save `page.html` on success
- store response metadata in `meta.json`
- fall back to Playwright when the static fetch fails or when content is empty

- [ ] **Step 4: Implement the worker loop for pending captures**

`worker.py` should:

- load the oldest pending `Capture`
- set `started_at`, `attempt_count`, and `status="running"`
- call the fetcher
- update `Capture.status` to `success`, `partial_success`, or `failed`
- store error text for failures

Keep the worker single-process and polling-based for the MVP.

- [ ] **Step 5: Run the tests to verify they pass**

Run: `uv run pytest tests/archive/test_fetcher.py -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add src/linkharbor/archive/storage.py src/linkharbor/archive/fetcher.py src/linkharbor/archive/worker.py src/linkharbor/models.py tests/archive/test_fetcher.py
git commit -m "feat: add capture worker and raw snapshot pipeline"
```

## Task 6: Extract Readable Content, Localize Assets, and Export Markdown

**Files:**
- Create: `src/linkharbor/archive/extractor.py`
- Modify: `src/linkharbor/archive/fetcher.py`
- Modify: `src/linkharbor/archive/storage.py`
- Test: `tests/archive/test_extractor.py`
- Create: `tests/fixtures/sample_article.html`

- [ ] **Step 1: Write the failing extraction tests**

```python
def test_extractor_writes_readable_html_and_markdown(tmp_path):
    result = extract_archive(
        html=(Path("tests/fixtures/sample_article.html").read_text()),
        base_url="https://example.com/post",
        archive_dir=tmp_path,
    )

    assert (tmp_path / "readable.html").exists()
    assert (tmp_path / "content.md").exists()
    assert "Example heading" in (tmp_path / "content.md").read_text()


def test_extractor_downloads_and_rewrites_main_images(tmp_path, respx_mock):
    html = '<html><body><article><h1>Example heading</h1><img src="https://example.com/hero.png"></article></body></html>'
    respx_mock.get("https://example.com/hero.png").respond(200, content=b"fake-image")

    extract_archive(html=html, base_url="https://example.com/post", archive_dir=tmp_path)

    assert (tmp_path / "assets" / "hero.png").exists()
    assert 'src="assets/hero.png"' in (tmp_path / "readable.html").read_text()
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/archive/test_extractor.py -v`
Expected: FAIL because extraction and asset localization do not exist yet

- [ ] **Step 3: Implement readable extraction and asset localization**

`extractor.py` should:

- prefer `trafilatura.extract(html, output_format="html", include_images=True)`
- fall back to `readability-lxml` if extraction is empty
- parse the readable HTML with BeautifulSoup
- download main `img` assets into `assets/`
- rewrite localized image paths in `readable.html`

Representative shape:

```python
def extract_archive(html: str, base_url: str, archive_dir: Path) -> ExtractionResult:
    readable_html = extract_readable_html(html, base_url)
    localized_html = localize_images(readable_html, base_url, archive_dir)
    markdown = markdownify(localized_html)
    return write_extraction_outputs(archive_dir, localized_html, markdown)
```

- [ ] **Step 4: Export Markdown and integrate extraction into the worker**

Use `markdownify` to convert localized readable HTML into `content.md`.

Store:

- title
- source URL
- capture timestamp
- capture status

in frontmatter at the top of `content.md`.

- [ ] **Step 5: Run the tests to verify they pass**

Run: `uv run pytest tests/archive/test_extractor.py -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add src/linkharbor/archive/extractor.py src/linkharbor/archive/fetcher.py src/linkharbor/archive/storage.py tests/archive/test_extractor.py tests/fixtures/sample_article.html
git commit -m "feat: generate readable archives and markdown exports"
```

## Task 7: Ship the Local Reader UI, Failed-Capture View, and Retry Action

**Files:**
- Create: `src/linkharbor/web/__init__.py`
- Create: `src/linkharbor/web/routes.py`
- Create: `src/linkharbor/templates/layout.html`
- Create: `src/linkharbor/templates/index.html`
- Create: `src/linkharbor/templates/entry_detail.html`
- Create: `src/linkharbor/static/app.css`
- Modify: `src/linkharbor/main.py`
- Modify: `src/linkharbor/archive/worker.py`
- Modify: `tests/conftest.py`
- Test: `tests/web/test_reader.py`
- Modify: `README.md`

- [ ] **Step 1: Write the failing reader tests**

```python
def test_archive_index_lists_entries(test_client, seeded_entry):
    response = test_client.get("/")

    assert response.status_code == 200
    assert seeded_entry.title in response.text


def test_failed_entry_can_be_requeued(test_client, failed_capture):
    response = test_client.post(f"/entries/{failed_capture.entry_id}/retry", follow_redirects=False)

    assert response.status_code == 303
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/web/test_reader.py -v`
Expected: FAIL because the reader routes and templates do not exist yet

- [ ] **Step 3: Implement the reader routes and templates**

Required routes:

- `GET /`
- `GET /entries/{entry_id}`
- `GET /failed`
- `POST /entries/{entry_id}/retry`

The detail page must render tabs or links for:

- readable HTML
- raw snapshot HTML
- Markdown view
- metadata JSON

- [ ] **Step 4: Add minimal styling and retry behavior**

`app.css` should keep the UI simple:

- left rail for archive/failures
- searchable list
- readable content column
- obvious status badges for `success`, `partial_success`, and `failed`

`retry` should create a new pending `Capture` if there is no capture already queued/running for the same entry.

Extend `tests/conftest.py` with:

- `seeded_entry(session)` creating one archived entry with local artifact paths
- `failed_capture(session)` creating one failed capture linked to an entry

- [ ] **Step 5: Run the reader tests and the full suite**

Run: `uv run pytest tests/web/test_reader.py -v`
Expected: PASS

Run: `uv run pytest -v`
Expected: all tests PASS

- [ ] **Step 6: Update the README and commit**

Document:

- local setup with `uv sync --extra dev`
- `uv run playwright install chromium`
- how to run the web app
- how to run the worker
- how to configure the WeChat callback URL and token
- what archive files are produced on disk

Then commit:

```bash
git add src/linkharbor/web src/linkharbor/templates src/linkharbor/static src/linkharbor/main.py src/linkharbor/archive/worker.py tests/conftest.py tests/web/test_reader.py README.md
git commit -m "feat: add local archive reader and retry flow"
```

## Manual Verification Checklist

- [ ] Start the app: `uv run uvicorn linkharbor.main:app --reload`
- [ ] Start the worker in another shell: `uv run python -m linkharbor.archive.worker`
- [ ] Verify `GET /health` returns `{"status": "ok"}`
- [ ] Complete WeChat callback URL verification against `/wechat/callback`
- [ ] Send a message containing a normal article URL from the allowlisted sender account
- [ ] Confirm one receipt record, one entry, one capture, and archive files appear on disk
- [ ] Open the local reader and confirm readable HTML, raw snapshot HTML, Markdown, and metadata are visible
- [ ] Re-send the same URL with tracking parameters and confirm the system reuses the existing entry
- [ ] Send a dead URL and confirm the failure appears under `/failed`
