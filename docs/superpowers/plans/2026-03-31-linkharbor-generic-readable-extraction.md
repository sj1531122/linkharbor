# LinkHarbor Generic Readable Extraction Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Improve generic readable extraction so archived entries favor real article content over whole-page chrome and boilerplate.

**Architecture:** Keep `trafilatura` and `readability-lxml` as baseline extractors, add a generic DOM pre-cleaning and candidate-scoring layer, and choose the best readable candidate instead of falling back to the full original page. Keep the implementation localized to the archive extractor and its tests.

**Tech Stack:** Python 3.11+, BeautifulSoup, trafilatura, readability-lxml, pytest

---

## Planned File Changes

- Modify: `src/linkharbor/archive/extractor.py`
  Responsibility: generic DOM cleanup, candidate building, candidate scoring, and best-candidate selection
- Modify: `tests/archive/test_extractor.py`
  Responsibility: noisy-page and generic readable-extraction regression tests
- Optional Modify: `tests/fixtures/sample_article.html`
  Responsibility: only if an additional fixture split is clearer than inline HTML

### Task 1: Add Red Tests for Generic Candidate Selection

**Files:**
- Modify: `tests/archive/test_extractor.py`

- [ ] **Step 1: Write a failing test for a noisy page where legal/footer text must be dropped**
- [ ] **Step 2: Run `~/.local/bin/uv run --extra dev pytest tests/archive/test_extractor.py::test_extractor_prefers_main_article_over_footer_noise -q` and verify it fails**
- [ ] **Step 3: Write a failing test for a content page with article text and inline images where the extractor must not return the whole page**
- [ ] **Step 4: Run `~/.local/bin/uv run --extra dev pytest tests/archive/test_extractor.py::test_extractor_keeps_main_content_without_falling_back_to_whole_page -q` and verify it fails**

### Task 2: Implement Generic DOM Cleanup and Candidate Scoring

**Files:**
- Modify: `src/linkharbor/archive/extractor.py`

- [ ] **Step 1: Add a pre-clean helper that removes obvious non-content elements from a copied DOM**
- [ ] **Step 2: Add a generic block-scoring helper for likely article containers**
- [ ] **Step 3: Build candidates from `trafilatura`, `readability-lxml`, and the scored DOM**
- [ ] **Step 4: Add a candidate-quality scorer and choose the best candidate instead of returning the full original page**
- [ ] **Step 5: Run the two new extractor tests and verify they pass**

### Task 3: Regression Verification for Existing Archive Behavior

**Files:**
- Modify: `tests/archive/test_extractor.py`

- [ ] **Step 1: Re-run the full extractor test file**
- [ ] **Step 2: Verify existing simple article and image-localization tests remain green**
- [ ] **Step 3: If a regression appears, adjust scoring thresholds rather than restoring whole-page fallback**

### Task 4: Full Verification

**Files:**
- Verify only

- [ ] **Step 1: Run `~/.local/bin/uv run --extra dev pytest tests/archive/test_extractor.py -q`**
- [ ] **Step 2: Run `~/.local/bin/uv run --extra dev pytest -q`**
- [ ] **Step 3: Summarize remaining extraction gaps that may still require future site-specific enhancers**
