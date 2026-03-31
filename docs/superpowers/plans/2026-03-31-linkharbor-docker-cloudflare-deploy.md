# LinkHarbor Docker Cloudflare Deploy Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a Docker Compose deployment for LinkHarbor that keeps the reader local on `127.0.0.1:8000` and exposes only `https://wechat.yinyanbo.eu.org/wechat/callback` through Cloudflare Tunnel.

**Architecture:** Build one application image used by both `app` and `worker`, persist SQLite and archive data under a shared `/data` mount, and run a dedicated `cloudflared` service with a hostname/path-restricted ingress config. Keep deployment behavior documented in repo-level config files and README instructions.

**Tech Stack:** Docker, Docker Compose, Cloudflare Tunnel, Python 3.12, uv, FastAPI, Playwright Chromium

---

## Planned File Changes

- Create: `Dockerfile`
  Responsibility: Build runtime image with Python deps and Playwright Chromium support
- Create: `.dockerignore`
  Responsibility: Keep image context small and avoid copying local data/venv/git internals
- Create: `docker-compose.yml`
  Responsibility: Define `app`, `worker`, and `cloudflared` services plus shared volumes/env
- Create: `deploy/cloudflared/config.yml`
  Responsibility: Restrict public exposure to `wechat.yinyanbo.eu.org/wechat/callback`
- Modify: `.env.example`
  Responsibility: Document Docker/runtime/tunnel variables
- Modify: `README.md`
  Responsibility: Add Docker + Cloudflare Tunnel setup/run instructions
- Create: `tests/test_deploy_files.py`
  Responsibility: Verify deployment files exist and contain the required topology

### Task 1: Add Deployment File Tests

**Files:**
- Create: `tests/test_deploy_files.py`

- [ ] **Step 1: Write failing tests for Docker, Compose, and Cloudflare config expectations**
- [ ] **Step 2: Run the deploy-file tests and verify they fail because the files do not exist yet**
- [ ] **Step 3: Keep the assertions focused on real requirements: 3 services, local-only reader bind, callback-only tunnel path**
- [ ] **Step 4: Re-run the deploy-file tests only after implementation**

### Task 2: Build the Container Image and Compose Topology

**Files:**
- Create: `Dockerfile`
- Create: `.dockerignore`
- Create: `docker-compose.yml`

- [ ] **Step 1: Implement a single application image for both `app` and `worker`**
- [ ] **Step 2: Publish `app` as `127.0.0.1:8000:8000`**
- [ ] **Step 3: Share host-mounted `/data` between `app` and `worker`**
- [ ] **Step 4: Add a `cloudflared` service wired to a config file and tunnel token**
- [ ] **Step 5: Re-run deploy-file tests**

### Task 3: Add Cloudflare Tunnel Routing Rules

**Files:**
- Create: `deploy/cloudflared/config.yml`
- Modify: `docker-compose.yml`

- [ ] **Step 1: Define ingress for hostname `wechat.yinyanbo.eu.org` and path `/wechat/callback`**
- [ ] **Step 2: Add a fallback `http_status:404` rule**
- [ ] **Step 3: Ensure the config routes to `http://app:8000` on the compose network**
- [ ] **Step 4: Re-run deploy-file tests**

### Task 4: Document Operator Configuration

**Files:**
- Modify: `.env.example`
- Modify: `README.md`

- [ ] **Step 1: Document required runtime variables including `TUNNEL_TOKEN`**
- [ ] **Step 2: Document local reader URL, public callback URL, and compose startup commands**
- [ ] **Step 3: Document the Cloudflare Zero Trust steps needed to bind the hostname**
- [ ] **Step 4: Re-run deploy-file tests**

### Task 5: Verify the Deployment Artifacts

**Files:**
- Verify only

- [ ] **Step 1: Run `~/.local/bin/uv run pytest tests/test_deploy_files.py -v`**
- [ ] **Step 2: Run `~/.local/bin/uv run pytest -q` to ensure no regression in the app suite**
- [ ] **Step 3: If Docker is installed, run `docker compose config` and verify it exits successfully**
- [ ] **Step 4: Summarize any remaining manual operator steps**
