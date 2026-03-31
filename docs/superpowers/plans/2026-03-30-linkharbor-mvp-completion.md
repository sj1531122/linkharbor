# LinkHarbor MVP Completion Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Complete the remaining LinkHarbor MVP gaps so intake security, archive metadata, reader behavior, and worker operation are coherent end-to-end.

**Architecture:** Extend the existing FastAPI + SQLite + filesystem design rather than introducing new subsystems. Keep capture artifacts on disk, index key metadata in SQLite, and add a thin polling worker CLI plus a thin search/filter/snapshot reader layer.

**Tech Stack:** Python 3.11+, FastAPI, SQLAlchemy, SQLite, httpx, Playwright, trafilatura, Jinja2, pytest, uv

---

## Planned File Changes

- Modify: `src/linkharbor/config.py`
  Responsibility: Worker polling settings
- Modify: `src/linkharbor/models.py`
  Responsibility: Optional entry title and capture timestamps remain queryable
- Modify: `src/linkharbor/intake/routes.py`
  Responsibility: Enforce POST signature verification
- Modify: `src/linkharbor/intake/service.py`
  Responsibility: Restrict intake to supported message types
- Modify: `src/linkharbor/archive/fetcher.py`
  Responsibility: Record richer snapshot metadata
- Modify: `src/linkharbor/archive/extractor.py`
  Responsibility: Return asset metadata and richer markdown/meta content
- Modify: `src/linkharbor/archive/worker.py`
  Responsibility: Persist asset rows, entry title, and capture metadata
- Create: `src/linkharbor/worker.py`
  Responsibility: Long-running worker loop CLI
- Modify: `src/linkharbor/web/routes.py`
  Responsibility: Search, source filter, snapshot loading, and detail context
- Modify: `src/linkharbor/templates/index.html`
  Responsibility: Search and source filter form
- Modify: `src/linkharbor/templates/entry_detail.html`
  Responsibility: Snapshot and richer detail rendering
- Modify: `README.md`
  Responsibility: Updated run instructions
- Modify: `.env.example`
  Responsibility: Document runtime variables
- Modify: `tests/conftest.py`
  Responsibility: Seed richer archive fixtures
- Modify: `tests/intake/test_wechat_callback.py`
  Responsibility: POST signature and message-scope tests
- Modify: `tests/archive/test_extractor.py`
  Responsibility: Metadata and asset persistence tests
- Modify: `tests/archive/test_fetcher.py`
  Responsibility: Snapshot metadata tests
- Create: `tests/test_worker_cli.py`
  Responsibility: Worker loop tests
- Modify: `tests/web/test_reader.py`
  Responsibility: Snapshot, search, and source filter tests

## Task 1: Secure and Constrain WeChat Intake

**Files:**
- Modify: `src/linkharbor/intake/routes.py`
- Modify: `src/linkharbor/intake/service.py`
- Modify: `tests/intake/test_wechat_callback.py`

- [ ] **Step 1: Write failing intake tests for POST signature verification and non-text messages**
- [ ] **Step 2: Run only intake tests and verify the new cases fail for the expected reason**
- [ ] **Step 3: Implement POST signature verification and explicit `text` message gating**
- [ ] **Step 4: Re-run intake tests and verify they pass**

## Task 2: Enrich Snapshot and Extraction Metadata

**Files:**
- Modify: `src/linkharbor/models.py`
- Modify: `src/linkharbor/archive/fetcher.py`
- Modify: `src/linkharbor/archive/extractor.py`
- Modify: `src/linkharbor/archive/worker.py`
- Modify: `tests/archive/test_fetcher.py`
- Modify: `tests/archive/test_extractor.py`

- [ ] **Step 1: Write failing archive tests for richer metadata, snapshot path selection, and asset row persistence**
- [ ] **Step 2: Run only archive tests and verify the new cases fail**
- [ ] **Step 3: Implement enriched metadata writing, asset reporting, and SQLite persistence**
- [ ] **Step 4: Re-run archive tests and verify they pass**

## Task 3: Complete Reader Snapshot/Search/Filter Behavior

**Files:**
- Modify: `src/linkharbor/web/routes.py`
- Modify: `src/linkharbor/templates/index.html`
- Modify: `src/linkharbor/templates/entry_detail.html`
- Modify: `tests/conftest.py`
- Modify: `tests/web/test_reader.py`

- [ ] **Step 1: Write failing reader tests for snapshot rendering, search, and source filtering**
- [ ] **Step 2: Run only reader tests and verify the new cases fail**
- [ ] **Step 3: Implement search/filter query handling and snapshot detail rendering**
- [ ] **Step 4: Re-run reader tests and verify they pass**

## Task 4: Add a Long-Running Worker Command

**Files:**
- Modify: `src/linkharbor/config.py`
- Create: `src/linkharbor/worker.py`
- Create: `tests/test_worker_cli.py`
- Modify: `README.md`
- Modify: `.env.example`

- [ ] **Step 1: Write failing worker CLI tests for repeated polling behavior**
- [ ] **Step 2: Run worker CLI tests and verify they fail**
- [ ] **Step 3: Implement polling worker command and document how to run it**
- [ ] **Step 4: Re-run worker CLI tests and verify they pass**

## Task 5: Run Full Verification

**Files:**
- Verify only

- [ ] **Step 1: Run the full test suite**
- [ ] **Step 2: Review README and `.env.example` against implemented behavior**
- [ ] **Step 3: Summarize shipped capability and remaining non-goals**
