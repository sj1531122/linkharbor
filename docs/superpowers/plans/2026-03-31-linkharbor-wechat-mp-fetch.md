# LinkHarbor WeChat MP Dedicated Fetch Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a dedicated `mp.weixin.qq.com` fetch path that retries blocked WeChat article pages with operator-supplied credentials and degrades clearly when real article HTML still cannot be recovered.

**Architecture:** Keep the current archive pipeline intact for non-WeChat URLs. Add a focused WeChat helper module for URL detection, block-page detection, and credentialed request construction, then refactor the fetcher to orchestrate generic fetch, WeChat retry, and final fallback while preserving metadata through the existing worker/extractor flow.

**Tech Stack:** Python 3.11+, FastAPI settings, httpx, Playwright, pytest, respx

---

## Planned File Changes

- Create: `src/linkharbor/archive/wechat.py`
  Responsibility: detect WeChat article URLs, detect blocked WeChat HTML, parse credential config, and build credentialed request headers/cookies without leaking secrets
- Modify: `src/linkharbor/archive/fetcher.py`
  Responsibility: orchestrate generic fetch, WeChat-specific retry, metadata writing, and clearer result semantics
- Modify: `src/linkharbor/archive/worker.py`
  Responsibility: pass resolved settings into the fetch layer and preserve fetcher metadata during normal archive processing
- Modify: `src/linkharbor/config.py`
  Responsibility: add typed settings for WeChat article fetch credentials
- Modify: `tests/archive/test_fetcher.py`
  Responsibility: regression tests for WeChat detection, block-page retry, degraded outcomes, and metadata persistence
- Modify: `tests/test_bootstrap.py`
  Responsibility: settings parsing coverage for the new WeChat credential env input
- Modify: `tests/conftest.py`
  Responsibility: add test settings fixture values for the new config only if needed by tests
- Modify: `.env.example`
  Responsibility: document the new optional WeChat article credential env var shape
- Modify: `README.md`
  Responsibility: document the operator flow and clarify that dedicated WeChat article fetching is optional and used only when anonymous fetch is blocked

### Task 1: Add Settings Coverage For WeChat Article Credentials

**Files:**
- Modify: `tests/test_bootstrap.py`
- Modify: `src/linkharbor/config.py`
- Modify: `tests/conftest.py` only if fixture defaults need to include the new field

- [ ] **Step 1: Write a failing settings parsing test for the new credential env value**

```python
def test_settings_parse_wechat_article_credentials(tmp_path: Path):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(
            [
                "LINKHARBOR_WECHAT_TOKEN=test-token",
                'LINKHARBOR_WECHAT_ARTICLE_CREDENTIALS={"cookie":"foo=bar; baz=qux"}',
            ]
        ),
        encoding="utf-8",
    )

    settings = Settings(_env_file=env_file)

    assert settings.wechat_article_credentials is not None
    assert settings.wechat_article_credentials.cookie == "foo=bar; baz=qux"
```

- [ ] **Step 2: Run the new settings test to verify it fails**

Run: `~/.local/bin/uv run --extra dev pytest tests/test_bootstrap.py::test_settings_parse_wechat_article_credentials -q`
Expected: FAIL because `Settings` does not expose or parse the new field yet

- [ ] **Step 3: Add a typed config model for WeChat article credentials**

```python
class WechatArticleCredentials(BaseModel):
    cookie: str
    user_agent: str | None = None
```

- [ ] **Step 4: Add the new optional settings field and parsing support**

```python
wechat_article_credentials: WechatArticleCredentials | None = None
```

- [ ] **Step 5: Re-run the settings test to verify it passes**

Run: `~/.local/bin/uv run --extra dev pytest tests/test_bootstrap.py::test_settings_parse_wechat_article_credentials -q`
Expected: PASS

- [ ] **Step 6: Run the full settings/bootstrap test file**

Run: `~/.local/bin/uv run --extra dev pytest tests/test_bootstrap.py -q`
Expected: PASS

- [ ] **Step 7: Commit the config slice**

```bash
git add src/linkharbor/config.py tests/test_bootstrap.py tests/conftest.py
git commit -m "feat: add wechat article credential settings"
```

### Task 2: Add WeChat URL And Block-Page Helpers

**Files:**
- Create: `src/linkharbor/archive/wechat.py`
- Modify: `tests/archive/test_fetcher.py`

- [ ] **Step 1: Write a failing URL detection test**

```python
def test_is_wechat_article_url_matches_mp_article_links():
    assert is_wechat_article_url("https://mp.weixin.qq.com/s?__biz=123") is True
    assert is_wechat_article_url("https://example.com/post") is False
```

- [ ] **Step 2: Run the URL detection test and verify it fails**

Run: `~/.local/bin/uv run --extra dev pytest tests/archive/test_fetcher.py::test_is_wechat_article_url_matches_mp_article_links -q`
Expected: FAIL because the helper module does not exist yet

- [ ] **Step 3: Write a failing blocked-page detection test using the known WeChat verification copy**

```python
def test_detects_wechat_block_page():
    html = "<html><body>环境异常，完成验证后即可继续访问。去验证</body></html>"
    assert looks_like_wechat_block_page(html) is True
```

- [ ] **Step 4: Run the block-page test and verify it fails**

Run: `~/.local/bin/uv run --extra dev pytest tests/archive/test_fetcher.py::test_detects_wechat_block_page -q`
Expected: FAIL because the helper does not exist yet

- [ ] **Step 5: Write a failing negative test so real article HTML is not misclassified**

```python
def test_wechat_block_page_detector_does_not_flag_real_article_html():
    html = "<html><body><h1>Story</h1><div id='js_content'>Real article body text.</div></body></html>"
    assert looks_like_wechat_block_page(html) is False
```

- [ ] **Step 6: Implement the helper module with focused pure functions**

```python
def is_wechat_article_url(url: str) -> bool: ...

def looks_like_wechat_block_page(html: str) -> bool: ...

def build_wechat_request_headers(credentials: WechatArticleCredentials) -> dict[str, str]: ...
```

- [ ] **Step 7: Run the three helper tests**

Run: `~/.local/bin/uv run --extra dev pytest tests/archive/test_fetcher.py -q -k "wechat_article_url or block_page"`
Expected: PASS

- [ ] **Step 8: Commit the helper slice**

```bash
git add src/linkharbor/archive/wechat.py tests/archive/test_fetcher.py
git commit -m "feat: add wechat article fetch helpers"
```

### Task 3: Refactor Fetcher To Retry Blocked WeChat Pages

**Files:**
- Modify: `tests/archive/test_fetcher.py`
- Modify: `src/linkharbor/archive/fetcher.py`
- Modify: `src/linkharbor/archive/worker.py`

- [ ] **Step 1: Write a failing fetcher test for the happy path where anonymous WeChat HTML is already real article content**

```python
def test_fetcher_keeps_success_when_wechat_html_is_real_article(tmp_path, respx_mock):
    respx_mock.get("https://mp.weixin.qq.com/s?__biz=123").respond(
        200,
        text="<html><body><div id='js_content'>Real article body</div></body></html>",
    )
    result = fetch_and_snapshot("https://mp.weixin.qq.com/s?__biz=123", tmp_path)
    assert result.status == "success"
```

- [ ] **Step 2: Write a failing fetcher test for blocked anonymous HTML with credentialed retry success**

```python
def test_fetcher_retries_blocked_wechat_page_with_credentials(tmp_path, monkeypatch):
    settings = Settings(wechat_article_credentials=WechatArticleCredentials(cookie="foo=bar"))
    ...
    assert metadata["wechat_credentials_used"] is True
    assert metadata["wechat_fetch_reason"] == "credential_retry_succeeded"
```

- [ ] **Step 3: Write a failing fetcher test for blocked anonymous HTML with missing credentials**

```python
def test_fetcher_marks_partial_success_for_blocked_wechat_page_without_credentials(tmp_path):
    ...
    assert result.status == "partial_success"
    assert metadata["wechat_blocked"] is True
    assert metadata["wechat_fetch_reason"] == "missing_credentials"
```

- [ ] **Step 4: Write a failing fetcher test for blocked anonymous HTML where credentialed retry is still blocked**

```python
def test_fetcher_marks_partial_success_when_wechat_retry_stays_blocked(tmp_path):
    ...
    assert metadata["wechat_fetch_reason"] == "blocked_after_retry"
```

- [ ] **Step 5: Run the WeChat-specific fetcher tests and verify they fail**

Run: `~/.local/bin/uv run --extra dev pytest tests/archive/test_fetcher.py -q -k "blocked_wechat or credential_retry or real_article"`
Expected: FAIL because `fetch_and_snapshot()` does not branch on WeChat behavior yet

- [ ] **Step 6: Refactor `fetcher.py` so the orchestration is explicit**

```python
def fetch_and_snapshot(url: str, archive_dir: Path, settings: Settings) -> SnapshotResult:
    ...
```

```python
def fetch_wechat_article_html(url: str, credentials: WechatArticleCredentials | None) -> tuple[str, dict[str, object], str]:
    ...
```

- [ ] **Step 7: Update the worker path to pass resolved settings explicitly**

```python
result = fetch_and_snapshot(entry.original_url, archive_dir, settings)
```

- [ ] **Step 8: Make `meta.json` capture WeChat-specific fields without logging secret values**

```python
metadata.update(
    {
        "wechat_blocked": True,
        "wechat_credentials_used": False,
        "wechat_fetch_reason": "missing_credentials",
    }
)
```

- [ ] **Step 9: Re-run the focused WeChat fetcher tests**

Run: `~/.local/bin/uv run --extra dev pytest tests/archive/test_fetcher.py -q -k "blocked_wechat or credential_retry or real_article"`
Expected: PASS

- [ ] **Step 10: Run the full fetcher test file**

Run: `~/.local/bin/uv run --extra dev pytest tests/archive/test_fetcher.py -q`
Expected: PASS

- [ ] **Step 11: Commit the fetcher slice**

```bash
git add src/linkharbor/archive/fetcher.py src/linkharbor/archive/worker.py tests/archive/test_fetcher.py
git commit -m "feat: retry blocked wechat article fetches"
```

### Task 4: Verify Worker Metadata Preservation And Operator Docs

**Files:**
- Modify: `tests/archive/test_fetcher.py`
- Modify: `.env.example`
- Modify: `README.md`

- [ ] **Step 1: Write a failing worker regression test that preserves extra fetcher metadata through extraction**

```python
def test_worker_preserves_wechat_fetch_metadata(session, settings, monkeypatch):
    ...
    assert metadata["wechat_fetch_reason"] == "credential_retry_succeeded"
```

- [ ] **Step 2: Run the worker metadata test and verify it fails or exposes the gap**

Run: `~/.local/bin/uv run --extra dev pytest tests/archive/test_fetcher.py::test_worker_preserves_wechat_fetch_metadata -q`
Expected: FAIL if worker overwrites metadata incorrectly, or PASS and prove no code change is needed

- [ ] **Step 3: If the worker test fails, make the minimal fix needed in the existing worker metadata merge path**

```python
metadata = json.loads(result.meta_path.read_text(encoding="utf-8"))
metadata.update({...})
```

- [ ] **Step 4: Document the new optional env var in `.env.example`**

```bash
LINKHARBOR_WECHAT_ARTICLE_CREDENTIALS={"cookie":"foo=bar; baz=qux","user_agent":"Mozilla/5.0 ..."}
```

- [ ] **Step 5: Document the runtime behavior in `README.md`**

```markdown
- WeChat article fetch credentials are optional
- They are used only when `mp.weixin.qq.com` returns a verification page
- LinkHarbor does not capture these credentials automatically in phase one
```

- [ ] **Step 6: Run docs-adjacent regression coverage**

Run: `~/.local/bin/uv run --extra dev pytest tests/archive/test_fetcher.py -q`
Expected: PASS

- [ ] **Step 7: Commit the metadata/docs slice**

```bash
git add tests/archive/test_fetcher.py .env.example README.md
git commit -m "docs: describe wechat article credential flow"
```

### Task 5: Full Verification And Real-Sample Check

**Files:**
- Verify only

- [ ] **Step 1: Run all archive tests**

Run: `~/.local/bin/uv run --extra dev pytest tests/archive -q`
Expected: PASS

- [ ] **Step 2: Run the full test suite**

Run: `~/.local/bin/uv run --extra dev pytest -q`
Expected: PASS

- [ ] **Step 3: Rebuild the app and worker containers**

Run: `docker compose up -d --build app worker`
Expected: services restart cleanly with `app` and `worker` healthy or running

- [ ] **Step 4: Send one real blocked WeChat article through the existing intake path**

Run: reuse the configured WeChat callback flow or a local DB enqueue path already used for prior validation
Expected: new archive entry stores real article body instead of `环境异常`

- [ ] **Step 5: Verify the resulting archive artifacts**

Run: inspect `data/archive/<year>/<month>/<entry-id>/meta.json`, `readable.html`, and `content.md`
Expected: real title/body content present; metadata includes WeChat fetch markers without secret leakage

- [ ] **Step 6: Commit the verification-complete state**

```bash
git status
git add .
git commit -m "feat: support dedicated wechat article fetch retries"
```
