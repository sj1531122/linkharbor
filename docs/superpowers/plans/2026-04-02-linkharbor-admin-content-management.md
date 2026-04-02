# LinkHarbor Admin Content Management Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a password-protected `/admin` area for browsing archived entries and permanently deleting invalid content, while tightening the public homepage so it only shows `success` and `partial_success` entries.

**Architecture:** Keep the feature inside the existing FastAPI + Jinja app. Add a small admin package for auth, session-backed routes, and permanent delete orchestration; extract reusable archive/presentation helpers so the homepage and admin list share title and archive lookup logic; then render compact admin templates styled within the existing CSS bundle.

**Tech Stack:** Python 3.11+, FastAPI, Starlette SessionMiddleware, Jinja2, SQLAlchemy, hashlib/hmac/base64 from the standard library, pytest

---

## Planned File Changes

- Modify: `tests/test_bootstrap.py`
  Responsibility: lock admin settings parsing from `.env`
- Modify: `tests/web/test_reader.py`
  Responsibility: lock the new homepage visibility rule so `failed` entries stay off `/`
- Create: `tests/web/test_admin.py`
  Responsibility: cover admin login, auth redirect, list scopes, single delete, and bulk delete flows
- Create: `tests/test_admin_service.py`
  Responsibility: cover permanent delete semantics for database rows and archive directories
- Modify: `tests/test_deploy_files.py`
  Responsibility: require admin env vars and README setup guidance
- Modify: `src/linkharbor/config.py`
  Responsibility: add admin username, password hash, and session secret settings
- Modify: `src/linkharbor/main.py`
  Responsibility: add session middleware and include the admin router
- Create: `src/linkharbor/admin/__init__.py`
  Responsibility: define the admin package
- Create: `src/linkharbor/admin/auth.py`
  Responsibility: verify password hashes, manage session keys, and centralize admin auth helpers
- Create: `src/linkharbor/admin/service.py`
  Responsibility: permanently delete entries, related rows, and archive directories with result summaries
- Create: `src/linkharbor/admin/routes.py`
  Responsibility: implement login/logout, admin entry list, scoped filtering, single delete, and bulk delete endpoints
- Modify: `src/linkharbor/archive/storage.py`
  Responsibility: provide shared archive-directory lookup helpers for reader and delete code
- Create: `src/linkharbor/web/presentation.py`
  Responsibility: centralize derived entry title/source/archive metadata for homepage and admin list rendering
- Modify: `src/linkharbor/web/routes.py`
  Responsibility: filter homepage rows to visible statuses and reuse shared presentation helpers
- Create: `src/linkharbor/templates/admin_layout.html`
  Responsibility: provide shared admin chrome and flash message region
- Create: `src/linkharbor/templates/admin_login.html`
  Responsibility: render the login form and inline auth error state
- Create: `src/linkharbor/templates/admin_entries.html`
  Responsibility: render the scoped entry list with select-all, single delete, and bulk delete forms
- Modify: `src/linkharbor/static/app.css`
  Responsibility: add compact admin layout, table/list styling, button states, and destructive-action affordances
- Modify: `.env.example`
  Responsibility: document the required admin configuration variables
- Modify: `README.md`
  Responsibility: document admin setup, password-hash generation, login URL, and local/intranet usage guidance

### Task 1: Lock The Admin And Homepage Behavior With Red Tests

**Files:**
- Modify: `tests/test_bootstrap.py`
- Modify: `tests/web/test_reader.py`
- Create: `tests/web/test_admin.py`

- [ ] **Step 1: Add a failing settings parse test for the new admin env variables**

```python
def test_settings_parse_admin_credentials(tmp_path: Path):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(
            [
                "LINKHARBOR_ADMIN_USERNAME=admin",
                "LINKHARBOR_ADMIN_PASSWORD_HASH=pbkdf2_sha256$600000$c2FsdA$ZGlnaWVzdA",
                "LINKHARBOR_ADMIN_SESSION_SECRET=dev-admin-secret",
            ]
        ),
        encoding="utf-8",
    )

    settings = Settings(_env_file=env_file)

    assert settings.admin_username == "admin"
    assert settings.admin_password_hash.startswith("pbkdf2_sha256$")
    assert settings.admin_session_secret == "dev-admin-secret"
```

- [ ] **Step 2: Run the new settings test and verify it fails because `Settings` has no admin fields yet**

Run: `~/.local/bin/uv run pytest tests/test_bootstrap.py::test_settings_parse_admin_credentials -q`
Expected: FAIL with an attribute error or validation gap for missing admin settings

- [ ] **Step 3: Add a failing homepage regression test proving `failed` entries must not render on `/`**

```python
def test_archive_index_excludes_failed_entries_from_homepage(test_client, failed_capture):
    response = test_client.get("/")

    assert response.status_code == 200
    assert f'href="/entries/{failed_capture.entry_id}"' not in response.text
```

- [ ] **Step 4: Run the homepage regression test and verify it fails because `/` still loads all entries**

Run: `~/.local/bin/uv run pytest tests/web/test_reader.py::test_archive_index_excludes_failed_entries_from_homepage -q`
Expected: FAIL because the current homepage query still includes `failed` rows

- [ ] **Step 5: Create `tests/web/test_admin.py` with isolated admin-app helpers and failing auth route tests**

```python
ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "swordfish"


def _hash_test_password(password: str) -> str:
    salt = b"test-admin-salt"
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 600000)
    return (
        "pbkdf2_sha256$600000$"
        + base64.urlsafe_b64encode(salt).decode("ascii").rstrip("=")
        + "$"
        + base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
    )


ADMIN_PASSWORD_HASH = _hash_test_password(ADMIN_PASSWORD)


def _make_admin_client(tmp_path: Path) -> TestClient:
    settings = Settings(
        _env_file=None,
        data_dir=tmp_path,
        sqlite_path=tmp_path / "linkharbor.db",
        archive_root=tmp_path / "archive",
        wechat_token="test-token",
        allowed_sender_ids=["sender-123"],
        admin_username=ADMIN_USERNAME,
        admin_password_hash=ADMIN_PASSWORD_HASH,
        admin_session_secret="test-admin-session-secret",
    )
    return TestClient(create_app(settings))


def test_admin_entries_redirects_to_login_when_logged_out(tmp_path: Path):
    with _make_admin_client(tmp_path) as client:
        response = client.get("/admin/entries", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "/admin/login"
```

- [ ] **Step 6: Add a failing login flow test in the same file**

```python
def test_admin_login_sets_session_and_redirects_to_entries(tmp_path: Path):
    with _make_admin_client(tmp_path) as client:
        response = client.post(
            "/admin/login",
            data={"username": ADMIN_USERNAME, "password": ADMIN_PASSWORD},
            follow_redirects=False,
        )

    assert response.status_code == 303
    assert response.headers["location"] == "/admin/entries"
    assert "session=" in response.headers["set-cookie"]
```

- [ ] **Step 7: Run the new admin auth tests and verify they fail because `/admin/*` routes do not exist yet**

Run: `~/.local/bin/uv run pytest tests/web/test_admin.py -q`
Expected: FAIL with `404 Not Found` or route-setup failures for `/admin/login` and `/admin/entries`

- [ ] **Step 8: Commit the red-test slice**

```bash
git add tests/test_bootstrap.py tests/web/test_reader.py tests/web/test_admin.py
git commit -m "test: lock admin content management behavior"
```

### Task 2: Add Admin Settings, Session Auth, And Minimal Route Skeleton

**Files:**
- Modify: `src/linkharbor/config.py`
- Modify: `src/linkharbor/main.py`
- Create: `src/linkharbor/admin/__init__.py`
- Create: `src/linkharbor/admin/auth.py`
- Create: `src/linkharbor/admin/routes.py`
- Create: `src/linkharbor/templates/admin_layout.html`
- Create: `src/linkharbor/templates/admin_login.html`
- Create: `src/linkharbor/templates/admin_entries.html`

- [ ] **Step 1: Add admin settings fields to `Settings`**

```python
class Settings(BaseSettings):
    ...
    admin_username: str | None = None
    admin_password_hash: str | None = None
    admin_session_secret: str = "change-me-admin-session-secret"
```

- [ ] **Step 2: Create `src/linkharbor/admin/auth.py` with password verification and session helpers**

```python
ADMIN_SESSION_KEY = "linkharbor_admin_username"


def verify_admin_password(password: str, stored_hash: str) -> bool:
    scheme, iterations_text, salt_b64, digest_b64 = stored_hash.split("$", 3)
    derived = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        base64.urlsafe_b64decode(salt_b64 + "=="),
        int(iterations_text),
    )
    encoded = base64.urlsafe_b64encode(derived).decode("ascii").rstrip("=")
    return scheme == "pbkdf2_sha256" and hmac.compare_digest(encoded, digest_b64)
```

- [ ] **Step 3: Add admin-session helpers for login, logout, and auth checks**

```python
def log_in_admin(request: Request, username: str) -> None:
    request.session[ADMIN_SESSION_KEY] = username


def log_out_admin(request: Request) -> None:
    request.session.pop(ADMIN_SESSION_KEY, None)


def admin_is_authenticated(request: Request) -> bool:
    settings = request.app.state.settings
    return request.session.get(ADMIN_SESSION_KEY) == settings.admin_username
```

- [ ] **Step 4: Create `src/linkharbor/admin/routes.py` with minimal login, logout, and protected entries routes**

```python
router = APIRouter()


@router.get("/admin/login", response_class=HTMLResponse)
def admin_login_page(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(request, "admin_login.html", {"error": None})


@router.post("/admin/login")
def admin_login(request: Request, username: str = Form(), password: str = Form()) -> RedirectResponse:
    ...


@router.get("/admin/entries", response_class=HTMLResponse)
def admin_entries(request: Request) -> HTMLResponse:
    if not admin_is_authenticated(request):
        return RedirectResponse(url="/admin/login", status_code=303)
    return templates.TemplateResponse(request, "admin_entries.html", {"entries": []})
```

- [ ] **Step 5: Wire session middleware and the admin router into `create_app()`**

```python
app.add_middleware(
    SessionMiddleware,
    secret_key=resolved_settings.admin_session_secret,
    same_site="lax",
    https_only=False,
)
app.include_router(admin_router)
```

- [ ] **Step 6: Add minimal placeholder admin templates so the route tests can pass before full styling**

```html
<form method="post" action="/admin/login">
  <input name="username">
  <input name="password" type="password">
  <button type="submit">Sign in</button>
</form>
```

- [ ] **Step 7: Run the targeted settings and admin-auth tests and verify they pass**

Run: `~/.local/bin/uv run pytest tests/test_bootstrap.py::test_settings_parse_admin_credentials tests/web/test_admin.py -q`
Expected: PASS

- [ ] **Step 8: Commit the auth-plumbing slice**

```bash
git add src/linkharbor/config.py src/linkharbor/main.py src/linkharbor/admin src/linkharbor/templates/admin_layout.html src/linkharbor/templates/admin_login.html src/linkharbor/templates/admin_entries.html
git commit -m "feat: add admin auth plumbing"
```

### Task 3: Extract Shared Archive Helpers And Hide Failed Entries From The Homepage

**Files:**
- Modify: `src/linkharbor/archive/storage.py`
- Create: `src/linkharbor/web/presentation.py`
- Modify: `src/linkharbor/web/routes.py`

- [ ] **Step 1: Extend `archive/storage.py` with a reusable archive-directory lookup helper**

```python
def find_entry_archive_dir(archive_root: Path, entry_id: int) -> Path | None:
    matches = sorted(archive_root.glob(f"*/*/{entry_id}"))
    return matches[-1] if matches else None
```

- [ ] **Step 2: Create `src/linkharbor/web/presentation.py` for shared entry display metadata**

```python
HOMEPAGE_VISIBLE_STATUSES = ("success", "partial_success")


@dataclass(slots=True)
class EntryPresentation:
    title: str
    source_host: str
    metadata: dict[str, Any]


def build_entry_presentation(settings: Settings, entry: Entry) -> EntryPresentation:
    metadata = load_entry_metadata(settings.archive_root, entry.id)
    return EntryPresentation(
        title=metadata.get("title") or entry.original_url,
        source_host=urlsplit(entry.original_url).netloc or entry.original_url,
        metadata=metadata,
    )
```

- [ ] **Step 3: Move archive metadata loading off `web/routes.py` into the new presentation helper where it can be reused by admin pages**

```python
def load_entry_metadata(archive_root: Path, entry_id: int) -> dict[str, Any]:
    archive_dir = find_entry_archive_dir(archive_root, entry_id)
    ...
```

- [ ] **Step 4: Update `archive_index()` to query only visible statuses and reuse shared presentation helpers**

```python
entries = (
    session.query(Entry)
    .filter(Entry.status.in_(HOMEPAGE_VISIBLE_STATUSES))
    .order_by(Entry.id.desc())
    .all()
)
```

- [ ] **Step 5: Replace direct calls to the old private archive helpers in `web/routes.py` with imports from the shared modules**

```python
from linkharbor.archive.storage import find_entry_archive_dir
from linkharbor.web.presentation import HOMEPAGE_VISIBLE_STATUSES, build_entry_presentation, load_entry_metadata
```

- [ ] **Step 6: Run the homepage regression and a focused reader subset**

Run: `~/.local/bin/uv run pytest tests/web/test_reader.py -q -k "archive_index_excludes_failed_entries_from_homepage or archive_index_lists_entries or failed_view"`
Expected: PASS, with `/` no longer rendering the failed fixture entry

- [ ] **Step 7: Commit the homepage-visibility slice**

```bash
git add src/linkharbor/archive/storage.py src/linkharbor/web/presentation.py src/linkharbor/web/routes.py
git commit -m "feat: hide failed entries from homepage"
```

### Task 4: Implement And Lock The Permanent Delete Service

**Files:**
- Create: `tests/test_admin_service.py`
- Create: `src/linkharbor/admin/service.py`

- [ ] **Step 1: Add a failing service test that deletes one entry plus all related rows and archive files**

```python
def test_delete_entry_removes_related_rows_and_archive_dir(session: Session, settings: Settings):
    entry = Entry(
        original_url="https://example.com/delete-me",
        normalized_url="https://example.com/delete-me",
        status="success",
    )
    session.add(entry)
    session.flush()

    capture = Capture(entry_id=entry.id, status="failed", error="boom")
    asset = Asset(entry_id=entry.id, source_url="https://example.com/cover.png", local_path="assets/cover.png")
    session.add_all([capture, asset])
    session.flush()
    session.add(AssetReplica(asset_id=asset.id, backend="local", status="ready", local_path="assets/cover.png"))
    session.add(MessageLink(entry_id=entry.id, url=entry.original_url))
    session.commit()

    archive_dir = settings.archive_root / "2026" / "03" / str(entry.id)
    archive_dir.mkdir(parents=True, exist_ok=True)

    result = delete_entry(session, settings, entry.id)

    assert result.deleted is True
    assert session.get(Entry, entry.id) is None
    assert not archive_dir.exists()
```

- [ ] **Step 2: Run the new service test and verify it fails because the delete service does not exist yet**

Run: `~/.local/bin/uv run pytest tests/test_admin_service.py::test_delete_entry_removes_related_rows_and_archive_dir -q`
Expected: FAIL with import errors or undefined delete-service symbols

- [ ] **Step 3: Add a failing partial-success test for archive cleanup errors after the database commit**

```python
def test_delete_entry_reports_archive_cleanup_failure_after_db_delete(
    session: Session, settings: Settings, monkeypatch: pytest.MonkeyPatch
):
    ...
    monkeypatch.setattr("linkharbor.admin.service.shutil.rmtree", _boom)

    result = delete_entry(session, settings, entry.id)

    assert result.deleted is True
    assert result.archive_cleanup_failed is True
    assert session.get(Entry, entry.id) is None
```

- [ ] **Step 4: Run the cleanup-failure test and verify it fails before the service implements that contract**

Run: `~/.local/bin/uv run pytest tests/test_admin_service.py::test_delete_entry_reports_archive_cleanup_failure_after_db_delete -q`
Expected: FAIL because the result object and cleanup handling do not exist yet

- [ ] **Step 5: Create `src/linkharbor/admin/service.py` with a result dataclass and the deletion flow from the approved spec**

```python
@dataclass(slots=True)
class DeleteEntryResult:
    entry_id: int
    deleted: bool
    archive_cleanup_failed: bool = False
    error: str | None = None


def delete_entry(session: Session, settings: Settings, entry_id: int) -> DeleteEntryResult:
    ...


def delete_entries(session: Session, settings: Settings, entry_ids: list[int]) -> list[DeleteEntryResult]:
    return [delete_entry(session, settings, entry_id) for entry_id in entry_ids]
```

- [ ] **Step 6: Delete dependent rows in the correct order and only remove the archive directory after the DB commit**

```python
asset_ids = [asset_id for (asset_id,) in session.query(Asset.id).filter(Asset.entry_id == entry_id).all()]
if asset_ids:
    session.query(AssetReplica).filter(AssetReplica.asset_id.in_(asset_ids)).delete(synchronize_session=False)
session.query(Asset).filter(Asset.entry_id == entry_id).delete(synchronize_session=False)
session.query(Capture).filter(Capture.entry_id == entry_id).delete(synchronize_session=False)
session.query(MessageLink).filter(MessageLink.entry_id == entry_id).delete(synchronize_session=False)
session.delete(entry)
session.commit()
```

- [ ] **Step 7: Run the new service test file and verify both delete contracts pass**

Run: `~/.local/bin/uv run pytest tests/test_admin_service.py -q`
Expected: PASS

- [ ] **Step 8: Commit the delete-service slice**

```bash
git add tests/test_admin_service.py src/linkharbor/admin/service.py
git commit -m "feat: add admin entry deletion service"
```

### Task 5: Build The Admin Entries UI, Scoped Listing, And Delete Flows

**Files:**
- Modify: `tests/web/test_admin.py`
- Modify: `src/linkharbor/admin/routes.py`
- Modify: `src/linkharbor/web/presentation.py`
- Modify: `src/linkharbor/static/app.css`
- Modify: `src/linkharbor/templates/admin_layout.html`
- Modify: `src/linkharbor/templates/admin_login.html`
- Modify: `src/linkharbor/templates/admin_entries.html`

- [ ] **Step 1: Expand `tests/web/test_admin.py` with a failing list test for the default `scope=all` view**

```python
def test_admin_entries_lists_all_entries_by_default(tmp_path: Path):
    with _make_admin_client(tmp_path) as client:
        _seed_entry(client.app.state.settings, "https://example.com/visible", "success")
        failed_entry = _seed_entry(client.app.state.settings, "https://example.com/failed", "failed")
        _log_in(client)

        response = client.get("/admin/entries")

    assert response.status_code == 200
    assert "https://example.com/visible" in response.text
    assert f"/entries/{failed_entry.id}" in response.text
```

- [ ] **Step 2: Add a failing scope test proving `scope=homepage` hides failed rows**

```python
def test_admin_entries_scope_homepage_only_shows_visible_statuses(tmp_path: Path):
    ...
    response = client.get("/admin/entries", params={"scope": "homepage"})

    assert response.status_code == 200
    assert "https://example.com/visible" in response.text
    assert "https://example.com/failed" not in response.text
```

- [ ] **Step 3: Add failing route tests for single delete and bulk delete**

```python
def test_admin_single_delete_removes_entry_and_redirects(tmp_path: Path):
    ...
    response = client.post(f"/admin/entries/{entry.id}/delete", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "/admin/entries"


def test_admin_bulk_delete_removes_selected_entries(tmp_path: Path):
    ...
    response = client.post("/admin/entries/delete", data={"entry_ids": [str(entry_a.id), str(entry_b.id)]}, follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "/admin/entries"
```

- [ ] **Step 4: Run the expanded admin route test file and verify the new list/delete assertions fail against the placeholder page**

Run: `~/.local/bin/uv run pytest tests/web/test_admin.py -q`
Expected: FAIL because `/admin/entries` still renders an empty placeholder and delete routes do not exist yet

- [ ] **Step 5: Extend `web/presentation.py` with a reusable admin-row builder**

```python
@dataclass(slots=True)
class AdminEntryRow:
    entry_id: int
    title: str
    original_url: str
    source_host: str
    status: str
    created_at: datetime
```

- [ ] **Step 6: Update `admin/routes.py` to query entries by scope, build row view models, and surface flash-style result messages**

```python
@router.get("/admin/entries", response_class=HTMLResponse)
def admin_entries(request: Request, scope: str = "all") -> HTMLResponse:
    if not admin_is_authenticated(request):
        return RedirectResponse(url="/admin/login", status_code=303)
    ...
    return templates.TemplateResponse(
        request,
        "admin_entries.html",
        {"entries": rows, "scope": resolved_scope, "flash": pop_admin_flash(request)},
    )
```

- [ ] **Step 7: Add single-delete and bulk-delete route handlers that call the shared delete service and redirect back to the list**

```python
@router.post("/admin/entries/{entry_id}/delete")
def admin_delete_entry(request: Request, entry_id: int) -> RedirectResponse:
    ...


@router.post("/admin/entries/delete")
def admin_bulk_delete(request: Request, entry_ids: list[int] = Form()) -> RedirectResponse:
    ...
```

- [ ] **Step 8: Replace the placeholder admin templates with the real login and entries markup, including confirm dialogs and bulk selection controls**

```html
<form method="post" action="/admin/entries/delete" onsubmit="return confirm('Permanently delete the selected entries?');">
  <input type="hidden" name="scope" value="{{ scope }}">
  <button type="submit">Delete selected</button>
  <table class="admin-table">
    ...
  </table>
</form>
```

- [ ] **Step 9: Add admin-specific layout and dense table styling to `app.css`**

```css
.admin-shell { max-width: 1200px; margin: 0 auto; padding: 32px; }
.admin-table { width: 100%; border-collapse: collapse; }
.admin-danger-button { background: #7f3027; color: #fff8f3; }
```

- [ ] **Step 10: Run the focused admin route suite and verify the login, scope, and delete flows pass**

Run: `~/.local/bin/uv run pytest tests/web/test_admin.py -q`
Expected: PASS

- [ ] **Step 11: Commit the admin UI slice**

```bash
git add tests/web/test_admin.py src/linkharbor/admin/routes.py src/linkharbor/web/presentation.py src/linkharbor/templates/admin_layout.html src/linkharbor/templates/admin_login.html src/linkharbor/templates/admin_entries.html src/linkharbor/static/app.css
git commit -m "feat: add admin entry management pages"
```

### Task 6: Document Admin Setup And Finish Verification

**Files:**
- Modify: `tests/test_deploy_files.py`
- Modify: `.env.example`
- Modify: `README.md`

- [ ] **Step 1: Add a failing deployment-docs test for the admin env vars and README guidance**

```python
def test_deployment_docs_include_admin_management_variables():
    env_example = (REPO_ROOT / ".env.example").read_text(encoding="utf-8")
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")

    assert "LINKHARBOR_ADMIN_USERNAME=" in env_example
    assert "LINKHARBOR_ADMIN_PASSWORD_HASH=" in env_example
    assert "LINKHARBOR_ADMIN_SESSION_SECRET=" in env_example
    assert "http://127.0.0.1:8000/admin/login" in readme
    assert "local or intranet only" in readme
```

- [ ] **Step 2: Run the new docs test and verify it fails before the docs are updated**

Run: `~/.local/bin/uv run pytest tests/test_deploy_files.py::test_deployment_docs_include_admin_management_variables -q`
Expected: FAIL because the new admin variables and URL are not documented yet

- [ ] **Step 3: Update `.env.example` with the admin configuration placeholders**

```dotenv
LINKHARBOR_ADMIN_USERNAME=admin
LINKHARBOR_ADMIN_PASSWORD_HASH=pbkdf2_sha256$600000$replace-with-generated-salt$replace-with-generated-digest
LINKHARBOR_ADMIN_SESSION_SECRET=replace-with-random-session-secret
```

- [ ] **Step 4: Update `README.md` with admin setup, password-hash generation, login URL, and the local/intranet-only deployment note**

```bash
python - <<'PY'
import base64, hashlib, secrets
password = "replace-me".encode("utf-8")
salt = secrets.token_bytes(16)
digest = hashlib.pbkdf2_hmac("sha256", password, salt, 600000)
print("pbkdf2_sha256$600000$" + base64.urlsafe_b64encode(salt).decode().rstrip("=") + "$" + base64.urlsafe_b64encode(digest).decode().rstrip("="))
PY
```

- [ ] **Step 5: Run the updated docs test and verify it passes**

Run: `~/.local/bin/uv run pytest tests/test_deploy_files.py::test_deployment_docs_include_admin_management_variables -q`
Expected: PASS

- [ ] **Step 6: Commit the docs slice**

```bash
git add tests/test_deploy_files.py .env.example README.md
git commit -m "docs: add admin management setup"
```

- [ ] **Step 7: Run the full automated test suite**

Run: `~/.local/bin/uv run pytest -q`
Expected: PASS with the new admin tests included

- [ ] **Step 8: Rebuild the Docker app and worker and verify the health endpoint**

Run: `docker compose up -d --build app worker`
Expected: `flowus-app-1` and `flowus-worker-1` start successfully

Run: `curl -sS http://127.0.0.1:8000/health`
Expected: `{"status":"ok"}`

- [ ] **Step 9: Perform the manual smoke check for the new admin surface**

Open: `http://127.0.0.1:8000/admin/login`
Expected:
- login form renders
- valid credentials redirect to `/admin/entries`
- `All` and `Homepage Visible` views both load
- single-delete and bulk-delete controls render with confirmation prompts
