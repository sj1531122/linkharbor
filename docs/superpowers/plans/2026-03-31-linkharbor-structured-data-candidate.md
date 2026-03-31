# LinkHarbor Structured Data Candidate Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a generic structured-data readable candidate so JS-heavy pages can archive a usable title, summary, and primary image from embedded JSON.

**Architecture:** Extend the archive extractor with a new `structured-data` candidate built from JSON-LD and generic inline script JSON, normalize it into the existing HTML candidate shape, and let the current candidate scoring choose the best output. Keep the work localized to extractor logic and extractor tests.

**Tech Stack:** Python 3.11+, BeautifulSoup, stdlib `json`, trafilatura, readability-lxml, pytest

---

## Planned File Changes

- Modify: `src/linkharbor/archive/extractor.py`
  Responsibility: parse structured data sources, recognize content-like objects, build structured-data candidates, and integrate them into candidate selection
- Modify: `tests/archive/test_extractor.py`
  Responsibility: regression tests for JSON-LD, inline JSON extraction, config-object rejection, and candidate priority

### Task 1: Add Red Tests For Structured Data Candidates

**Files:**
- Modify: `tests/archive/test_extractor.py`

- [ ] **Step 1: Write a failing JSON-LD extraction test**

```python
def test_extractor_uses_json_ld_structured_data():
    readable = extract_readable_html(html, "https://example.com/post")
    assert "headline text" in readable
    assert "article body text" in readable
    assert "hero.jpg" in readable
```

- [ ] **Step 2: Run the JSON-LD test and verify it fails**

Run: `~/.local/bin/uv run --extra dev pytest tests/archive/test_extractor.py::test_extractor_uses_json_ld_structured_data -q`
Expected: FAIL because no structured-data candidate exists yet

- [ ] **Step 3: Write a failing inline script JSON extraction test**

```python
def test_extractor_uses_inline_script_structured_data():
    readable = extract_readable_html(html, "https://example.com/post")
    assert "summary text" in readable
    assert "cover.jpg" in readable
```

- [ ] **Step 4: Run the inline JSON test and verify it fails**

Run: `~/.local/bin/uv run --extra dev pytest tests/archive/test_extractor.py::test_extractor_uses_inline_script_structured_data -q`
Expected: FAIL because script-embedded JSON is not parsed yet

- [ ] **Step 5: Write a failing config-object rejection test**

```python
def test_extractor_ignores_config_like_inline_json():
    readable = extract_readable_html(html, "https://example.com/post")
    assert "featureFlag" not in readable
    assert "token" not in readable
```

- [ ] **Step 6: Run the config rejection test and verify it fails or proves the gap**

Run: `~/.local/bin/uv run --extra dev pytest tests/archive/test_extractor.py::test_extractor_ignores_config_like_inline_json -q`
Expected: FAIL or demonstrate that config-like JSON can still leak into readable output

### Task 2: Implement Structured Data Parsing Helpers

**Files:**
- Modify: `src/linkharbor/archive/extractor.py`

- [ ] **Step 1: Add helper constants for structured-data field families and config-like key penalties**
- [ ] **Step 2: Add bounded JSON traversal helpers for dict/list recursion**
- [ ] **Step 3: Add JSON-LD parsing helper for `application/ld+json` scripts**
- [ ] **Step 4: Add generic inline script JSON parsing helper with safe scan limits**
- [ ] **Step 5: Add content-object recognition helper that maps title/text/image fields into a normalized payload**

### Task 3: Build And Score Structured Data Candidates

**Files:**
- Modify: `src/linkharbor/archive/extractor.py`

- [ ] **Step 1: Add a helper that renders normalized structured content into `<article>` HTML**
- [ ] **Step 2: Build one or more `ReadableCandidate(source="structured-data", ...)` entries**
- [ ] **Step 3: Insert structured-data candidate generation into `_build_readable_candidates()`**
- [ ] **Step 4: Reuse existing candidate scoring so structured-data competes naturally with metadata, DOM, readability, and trafilatura**
- [ ] **Step 5: Run the new structured-data tests and verify they pass**

### Task 4: Regressions And Priority Checks

**Files:**
- Modify: `tests/archive/test_extractor.py`
- Modify: `src/linkharbor/archive/extractor.py` only if threshold tuning is needed

- [ ] **Step 1: Add or update a priority test where structured-data should beat plain metadata**
- [ ] **Step 2: Run `~/.local/bin/uv run --extra dev pytest tests/archive/test_extractor.py -q`**
- [ ] **Step 3: If an existing test regresses, tune structured-data filtering or score thresholds instead of adding site-specific branches**

### Task 5: Full Verification

**Files:**
- Verify only

- [ ] **Step 1: Run `~/.local/bin/uv run --extra dev pytest tests/archive/test_extractor.py -q`**
- [ ] **Step 2: Run `~/.local/bin/uv run --extra dev pytest -q`**
- [ ] **Step 3: Re-check the real archived sample page and summarize whether structured-data improved beyond the current metadata fallback**
