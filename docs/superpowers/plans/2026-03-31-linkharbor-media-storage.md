# LinkHarbor Media Storage Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a stable LinkHarbor-owned media layer that keeps local-first archive assets, replicates them to S3-compatible storage, and mirrors them to Telegram Channel as backup without exposing Telegram file URLs to the frontend.

**Architecture:** Extend the current local `assets/` flow into a logical asset plus replica model, then introduce a media service that resolves reads through LinkHarbor-owned routes instead of direct backend URLs. Keep capture success local-first, add asynchronous remote replication in the existing worker loop, and treat Telegram as backup-only recovery storage.

**Tech Stack:** FastAPI, SQLAlchemy, httpx, pytest, SQLite, S3-compatible object storage, Telegram Bot API

---

## Planned File Changes

- Create: `src/linkharbor/media/__init__.py`
- Create: `src/linkharbor/media/service.py`
- Create: `src/linkharbor/media/s3_backend.py`
- Create: `src/linkharbor/media/telegram_backend.py`
- Create: `src/linkharbor/media/sync.py`
- Create: `tests/media/test_service.py`
- Create: `tests/media/test_s3_backend.py`
- Create: `tests/media/test_telegram_backend.py`
- Create: `tests/web/test_media.py`
- Modify: `src/linkharbor/config.py`
- Modify: `src/linkharbor/models.py`
- Modify: `src/linkharbor/db.py`
- Modify: `src/linkharbor/archive/extractor.py`
- Modify: `src/linkharbor/archive/worker.py`
- Modify: `src/linkharbor/web/routes.py`
- Modify: `src/linkharbor/worker.py`
- Modify: `tests/archive/test_extractor.py`
- Modify: `tests/test_bootstrap.py`
- Modify: `tests/test_worker_cli.py`
- Modify: `.env.example`
- Modify: `README.md`

### Task 1: Add Schema And Settings Red Tests

**Files:**
- Modify: `tests/test_bootstrap.py`

- [ ] **Step 1: Add a failing bootstrap test that expects media replica support**

```python
def test_bootstrap_storage_creates_media_replica_table(tmp_path: Path):
    settings = Settings(
        data_dir=tmp_path,
        sqlite_path=tmp_path / "linkharbor.db",
        archive_root=tmp_path / "archive",
    )

    bootstrap_storage(settings)

    engine = get_engine(settings)
    table_names = set(inspect(engine).get_table_names())
    assert "asset_replicas" in table_names
```

- [ ] **Step 2: Run `~/.local/bin/uv run --extra dev pytest tests/test_bootstrap.py::test_bootstrap_storage_creates_media_replica_table -q`**
Expected: FAIL because `asset_replicas` does not exist.

- [ ] **Step 3: Add a failing settings test for S3 and Telegram media configuration parsing**

```python
def test_settings_parse_media_storage_config(tmp_path: Path):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(
            [
                "LINKHARBOR_MEDIA_S3_ENABLED=true",
                "LINKHARBOR_MEDIA_S3_BUCKET=archive-assets",
                "LINKHARBOR_MEDIA_TELEGRAM_ENABLED=true",
                "LINKHARBOR_MEDIA_TELEGRAM_CHAT_ID=-100123",
            ]
        ),
        encoding="utf-8",
    )

    settings = Settings(_env_file=env_file)

    assert settings.media_s3.enabled is True
    assert settings.media_telegram.chat_id == "-100123"
```

- [ ] **Step 4: Run `~/.local/bin/uv run --extra dev pytest tests/test_bootstrap.py::test_settings_parse_media_storage_config -q`**
Expected: FAIL because the settings models do not exist.

### Task 2: Implement Media Schema And Configuration

**Files:**
- Modify: `src/linkharbor/config.py`
- Modify: `src/linkharbor/models.py`
- Modify: `src/linkharbor/db.py`
- Modify: `tests/test_bootstrap.py`

- [ ] **Step 1: Add `MediaS3Settings` and `MediaTelegramSettings` models to `src/linkharbor/config.py`**

```python
class MediaS3Settings(BaseModel):
    enabled: bool = False
    endpoint: str | None = None
    bucket: str | None = None
    access_key_id: str | None = None
    secret_access_key: str | None = None
    public_base_url: str | None = None


class MediaTelegramSettings(BaseModel):
    enabled: bool = False
    bot_token: str | None = None
    chat_id: str | None = None
```

- [ ] **Step 2: Extend `Settings` with `media_s3` and `media_telegram` defaults and env parsing**
- [ ] **Step 3: Add an `AssetReplica` model in `src/linkharbor/models.py` and extend `Asset` with logical asset metadata such as `asset_name`, `sha256`, `mime_type`, and `size_bytes`**
- [ ] **Step 4: Add additive bootstrap migration logic in `src/linkharbor/db.py` so existing SQLite databases gain missing columns and the new `asset_replicas` table**
- [ ] **Step 5: Run `~/.local/bin/uv run --extra dev pytest tests/test_bootstrap.py -q`**
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add src/linkharbor/config.py src/linkharbor/models.py src/linkharbor/db.py tests/test_bootstrap.py
git commit -m "feat: add media storage schema"
```

### Task 3: Add Stable Media Route And Local-First Service

**Files:**
- Create: `src/linkharbor/media/__init__.py`
- Create: `src/linkharbor/media/service.py`
- Create: `tests/web/test_media.py`
- Modify: `src/linkharbor/web/routes.py`

- [ ] **Step 1: Add a failing route test for serving a local media replica through a LinkHarbor-owned stable path**

```python
def test_media_route_serves_local_replica(test_client, session, settings):
    response = test_client.get("/media/1/cover.png")
    assert response.status_code == 200
    assert response.content == b"fake-image"
```

- [ ] **Step 2: Run `~/.local/bin/uv run --extra dev pytest tests/web/test_media.py::test_media_route_serves_local_replica -q`**
Expected: FAIL because `/media/{entry_id}/{asset_name}` does not exist.

- [ ] **Step 3: Implement `MediaService` in `src/linkharbor/media/service.py` with a local-first resolver that loads asset and replica metadata and returns either a local file path or a backend fallback descriptor**

```python
class MediaService:
    def resolve_asset(self, session: Session, entry_id: int, asset_name: str) -> ResolvedAsset:
        ...
```

- [ ] **Step 4: Add `GET /media/{entry_id}/{asset_name}` to `src/linkharbor/web/routes.py` and serve local files through `FileResponse`**
- [ ] **Step 5: Keep the existing `/archive/{entry_id}/{asset_path}` route working by routing local archived assets through the same resolution path where practical**
- [ ] **Step 6: Run `~/.local/bin/uv run --extra dev pytest tests/web/test_media.py -q`**
Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add src/linkharbor/media/__init__.py src/linkharbor/media/service.py src/linkharbor/web/routes.py tests/web/test_media.py
git commit -m "feat: add stable media route"
```

### Task 4: Record Logical Assets And Local Replicas During Capture

**Files:**
- Modify: `src/linkharbor/archive/extractor.py`
- Modify: `src/linkharbor/archive/worker.py`
- Modify: `tests/archive/test_extractor.py`

- [ ] **Step 1: Add a failing worker test that expects both logical assets and a ready `local` replica to be persisted after extraction**

```python
def test_worker_persists_local_media_replica(session, settings, monkeypatch, respx_mock):
    ...
    assert session.query(Asset).count() == 1
    assert session.query(AssetReplica).filter_by(backend="local", status="ready").count() == 1
```

- [ ] **Step 2: Run `~/.local/bin/uv run --extra dev pytest tests/archive/test_extractor.py::test_worker_persists_local_media_replica -q`**
Expected: FAIL because replica records are not created.

- [ ] **Step 3: Update `src/linkharbor/archive/extractor.py` so `AssetRecord` carries logical metadata needed to persist asset identity**
- [ ] **Step 4: Update `src/linkharbor/archive/worker.py` to write one logical `Asset` plus a ready `local` `AssetReplica` for every localized file**
- [ ] **Step 5: Keep `meta.json` enrichment, but add a lightweight `media` summary that mirrors persisted asset names and available replicas**
- [ ] **Step 6: Run `~/.local/bin/uv run --extra dev pytest tests/archive/test_extractor.py -q`**
Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add src/linkharbor/archive/extractor.py src/linkharbor/archive/worker.py tests/archive/test_extractor.py
git commit -m "feat: persist media replicas"
```

### Task 5: Add S3-Compatible Replication And Read Fallback

**Files:**
- Create: `src/linkharbor/media/s3_backend.py`
- Create: `tests/media/test_s3_backend.py`
- Modify: `src/linkharbor/media/service.py`
- Modify: `src/linkharbor/media/sync.py`

- [ ] **Step 1: Add a failing backend test for uploading a local asset into S3-compatible storage and recording a stable object key**

```python
def test_s3_backend_uploads_local_asset(tmp_path, respx_mock):
    backend = S3MediaBackend(...)
    replica = backend.upload(...)
    assert replica.backend == "s3"
    assert replica.storage_key == "entries/1/assets/cover.png"
```

- [ ] **Step 2: Run `~/.local/bin/uv run --extra dev pytest tests/media/test_s3_backend.py::test_s3_backend_uploads_local_asset -q`**
Expected: FAIL because the backend does not exist.

- [ ] **Step 3: Implement `S3MediaBackend` with upload and signed/public URL resolution helpers**
- [ ] **Step 4: Add a failing route/service test that falls back to S3 when the local replica is missing but an S3 replica is ready**
- [ ] **Step 5: Run that targeted test and confirm it fails before implementation**
- [ ] **Step 6: Extend `MediaService` to resolve S3-backed reads when local files are absent**
- [ ] **Step 7: Create `src/linkharbor/media/sync.py` with a `sync_pending_s3_replicas(...)` helper that uploads pending local assets**
- [ ] **Step 8: Run `~/.local/bin/uv run --extra dev pytest tests/media/test_s3_backend.py tests/web/test_media.py -q`**
Expected: PASS.

- [ ] **Step 9: Commit**

```bash
git add src/linkharbor/media/s3_backend.py src/linkharbor/media/service.py src/linkharbor/media/sync.py tests/media/test_s3_backend.py tests/web/test_media.py
git commit -m "feat: add s3 media replication"
```

### Task 6: Add Telegram Channel Backup Without Serving Raw Telegram URLs

**Files:**
- Create: `src/linkharbor/media/telegram_backend.py`
- Create: `tests/media/test_telegram_backend.py`
- Modify: `src/linkharbor/media/sync.py`
- Modify: `src/linkharbor/media/service.py`

- [ ] **Step 1: Add a failing backend test for uploading an image as a Telegram document and storing recoverable Telegram identifiers**

```python
def test_telegram_backend_uploads_document_and_returns_replica(respx_mock, tmp_path):
    backend = TelegramMediaBackend(bot_token="token", chat_id="-100123")
    replica = backend.upload(...)
    assert replica.backend == "telegram"
    assert replica.telegram_message_id == "42"
    assert replica.telegram_file_id == "file-id"
```

- [ ] **Step 2: Run `~/.local/bin/uv run --extra dev pytest tests/media/test_telegram_backend.py::test_telegram_backend_uploads_document_and_returns_replica -q`**
Expected: FAIL because the backend does not exist.

- [ ] **Step 3: Implement `TelegramMediaBackend` using `sendDocument` so image bytes are preserved and store `message_id`, `file_id`, and `file_unique_id` rather than a file URL**
- [ ] **Step 4: Add a failing service test that uses a ready Telegram replica only as a recovery source, not as a frontend-exposed URL**
- [ ] **Step 5: Run that targeted test and confirm it fails before the implementation**
- [ ] **Step 6: Extend `MediaService` and `src/linkharbor/media/sync.py` so Telegram replicas can be created and later used to rehydrate a durable local or S3 copy**
- [ ] **Step 7: Run `~/.local/bin/uv run --extra dev pytest tests/media/test_telegram_backend.py tests/media/test_service.py -q`**
Expected: PASS.

- [ ] **Step 8: Commit**

```bash
git add src/linkharbor/media/telegram_backend.py src/linkharbor/media/service.py src/linkharbor/media/sync.py tests/media/test_telegram_backend.py tests/media/test_service.py
git commit -m "feat: add telegram media backup"
```

### Task 7: Extend The Worker Loop For Replica Sync And Repair

**Files:**
- Modify: `src/linkharbor/worker.py`
- Modify: `src/linkharbor/archive/worker.py`
- Modify: `tests/test_worker_cli.py`
- Modify: `tests/media/test_service.py`

- [ ] **Step 1: Add a failing worker test that expects pending replica sync to run between idle polling cycles**

```python
def test_run_worker_syncs_pending_media_replicas(settings, monkeypatch):
    events = []
    monkeypatch.setattr("linkharbor.worker.run_next_capture", lambda *args: None)
    monkeypatch.setattr("linkharbor.worker.sync_pending_media_replicas", lambda *args: events.append("sync"))
    run_worker(settings, max_loops=1)
    assert events == ["sync"]
```

- [ ] **Step 2: Run `~/.local/bin/uv run --extra dev pytest tests/test_worker_cli.py::test_run_worker_syncs_pending_media_replicas -q`**
Expected: FAIL because replica sync is not part of the worker loop.

- [ ] **Step 3: Add a `sync_pending_media_replicas(session, settings)` entry point in `src/linkharbor/media/sync.py` that processes one small unit of work at a time**
- [ ] **Step 4: Update `src/linkharbor/worker.py` so the existing worker loop runs capture work first and media sync work second**
- [ ] **Step 5: Add a repair-oriented test that recreates a missing local file from a ready remote replica record**
- [ ] **Step 6: Run `~/.local/bin/uv run --extra dev pytest tests/test_worker_cli.py tests/media/test_service.py -q`**
Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add src/linkharbor/worker.py src/linkharbor/archive/worker.py src/linkharbor/media/sync.py tests/test_worker_cli.py tests/media/test_service.py
git commit -m "feat: sync media replicas in worker"
```

### Task 8: Document Configuration And Verify End-To-End

**Files:**
- Modify: `.env.example`
- Modify: `README.md`

- [ ] **Step 1: Document all new `LINKHARBOR_MEDIA_*` settings in `.env.example`**
- [ ] **Step 2: Document the stable media route behavior, R2 configuration, and Telegram backup role in `README.md`**
- [ ] **Step 3: Run `~/.local/bin/uv run --extra dev pytest -q`**
Expected: PASS.

- [ ] **Step 4: Run a manual smoke test against the local demo stack**

```bash
curl -I http://127.0.0.1:8001/media/1/cover.png
curl -I http://127.0.0.1:8001/entries/1
```

Expected: `200` or an intentional LinkHarbor-controlled redirect for a ready remote replica.

- [ ] **Step 5: Commit**

```bash
git add .env.example README.md
git commit -m "docs: describe media storage configuration"
```
