# LinkHarbor Clean Reader Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make archived entry pages render as a clean long-form reading view while preserving access to snapshot, markdown, and metadata.

**Architecture:** Tighten the existing reader sanitization in the web layer, then update the detail template and CSS so readable content is the primary surface and raw artifacts are secondary. Keep storage and fetch behavior unchanged.

**Tech Stack:** FastAPI, Jinja2 templates, BeautifulSoup, pytest

---

## Planned File Changes

- Modify: `tests/web/test_reader.py`
- Modify: `src/linkharbor/web/routes.py`
- Modify: `src/linkharbor/templates/entry_detail.html`
- Modify: `src/linkharbor/static/app.css`

### Task 1: Add Reader Sanitization Red Tests

**Files:**
- Modify: `tests/web/test_reader.py`

- [ ] **Step 1: Add a failing test that strips inline presentation attributes and hidden nodes from readable HTML**
- [ ] **Step 2: Run `~/.local/bin/uv run --extra dev pytest tests/web/test_reader.py::test_entry_detail_strips_presentation_attrs_from_readable_html -q` and verify it fails**
- [ ] **Step 3: Add a failing test that the detail page promotes the readable view and renders snapshot/markdown/metadata in secondary sections**
- [ ] **Step 4: Run `~/.local/bin/uv run --extra dev pytest tests/web/test_reader.py::test_entry_detail_uses_reader_focused_layout -q` and verify it fails**

### Task 2: Implement Clean Reader Rendering

**Files:**
- Modify: `src/linkharbor/web/routes.py`
- Modify: `src/linkharbor/templates/entry_detail.html`
- Modify: `src/linkharbor/static/app.css`

- [ ] **Step 1: Add stronger reader sanitization helpers in `web/routes.py`**
- [ ] **Step 2: Preserve safe content attributes only**
- [ ] **Step 3: Redesign `entry_detail.html` so the reading view is primary**
- [ ] **Step 4: Add article-focused CSS for readable typography, spacing, images, blockquotes, and secondary artifact panels**
- [ ] **Step 5: Run `~/.local/bin/uv run --extra dev pytest tests/web/test_reader.py -q` and make the new tests pass**

### Task 3: Verify On The Local 8001 Demo

**Files:**
- Verify only

- [ ] **Step 1: Run `~/.local/bin/uv run --extra dev pytest -q`**
- [ ] **Step 2: Refresh `http://127.0.0.1:8001/entries/1` and confirm the page reads as a clean article**
