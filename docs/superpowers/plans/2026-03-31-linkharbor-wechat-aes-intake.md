# LinkHarbor WeChat AES Intake Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add inbound encrypted WeChat callback support without expanding into encrypted passive replies.

**Architecture:** Introduce a focused crypto helper for AES verification/decryption, wire it into the existing callback routes, and keep the existing plaintext intake path intact. Configuration remains optional so plaintext deployments do not break.

**Tech Stack:** Python 3.11+, FastAPI, SQLAlchemy, cryptography, pytest

---

## Planned File Changes

- Modify: `src/linkharbor/config.py`
  Responsibility: expose optional AES settings
- Create: `src/linkharbor/intake/crypto.py`
  Responsibility: verify and decrypt encrypted callback data
- Modify: `src/linkharbor/intake/routes.py`
  Responsibility: branch between plaintext and AES callback handling
- Modify: `.env.example`
  Responsibility: document optional AES settings
- Modify: `README.md`
  Responsibility: document plaintext vs AES callback configuration
- Modify: `pyproject.toml`
  Responsibility: add crypto dependency
- Modify: `tests/intake/test_wechat_callback.py`
  Responsibility: cover encrypted GET and POST flows

### Task 1: Add Red Tests for Encrypted Intake

**Files:**
- Modify: `tests/intake/test_wechat_callback.py`

- [ ] **Step 1: Write a failing GET test for encrypted `echostr` verification**
- [ ] **Step 2: Run the intake tests and verify the new test fails for missing AES handling**
- [ ] **Step 3: Write a failing POST test for encrypted message ingestion**
- [ ] **Step 4: Re-run the intake tests and verify the second test also fails**

### Task 2: Implement AES Crypto and Route Integration

**Files:**
- Create: `src/linkharbor/intake/crypto.py`
- Modify: `src/linkharbor/intake/routes.py`
- Modify: `src/linkharbor/config.py`
- Modify: `pyproject.toml`

- [ ] **Step 1: Add minimal crypto helpers for signature validation and AES-CBC decryption**
- [ ] **Step 2: Branch callback routes between plaintext and AES mode**
- [ ] **Step 3: Re-run intake tests and verify they pass**

### Task 3: Update Operator Docs

**Files:**
- Modify: `.env.example`
- Modify: `README.md`

- [ ] **Step 1: Document optional AES settings**
- [ ] **Step 2: Clarify that encrypted inbound callbacks are supported but encrypted passive replies are not**

### Task 4: Run Full Verification

**Files:**
- Verify only

- [ ] **Step 1: Run `~/.local/bin/uv run --extra dev pytest tests/intake/test_wechat_callback.py -q`**
- [ ] **Step 2: Run `~/.local/bin/uv run --extra dev pytest -q`**
- [ ] **Step 3: Summarize residual gaps**
