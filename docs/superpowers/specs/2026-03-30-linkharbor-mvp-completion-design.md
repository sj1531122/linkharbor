# LinkHarbor MVP Completion Design

Date: 2026-03-30

## Summary

Complete the remaining LinkHarbor MVP gaps so the existing pipeline is coherent end-to-end:

`verified WeChat callback -> constrained text intake -> queued captures -> repeatable worker -> richer local archive -> usable reader`

This is still the same product. It remains a personal offline archive system, not a FlowUs-style editor.

## Goals

- Verify both WeChat callback directions that matter in the MVP
- Only ingest supported message types
- Preserve richer archive metadata and asset records
- Expose snapshot and metadata locally in the reader
- Add basic archive search and source filtering
- Provide a real long-running worker command for local operation

## Non-Goals

- No editor, workspace, block system, or note-taking surface
- No background queue infrastructure beyond a simple local polling worker
- No multi-user access control
- No AI summarization or auto-tagging
- No production-grade deployment automation

## Remaining Gaps

### Intake

- `POST /wechat/callback` currently accepts payloads without verifying the request signature.
- The intake path does not enforce `MsgType == text`.
- Unsupported or unauthorized messages are silently ignored, but the behavior is not explicitly tested.

### Archive Pipeline

- Localized images are written to disk but not indexed in the `assets` table.
- Metadata written to `meta.json` is minimal and does not include enough fields for reader/debug use.
- Markdown export lacks title, original URL, capture time, and local file references.
- The worker only exists as a single-step function and cannot run as a polling command.

### Reader

- The detail page labels a snapshot tab but does not actually render a snapshot body.
- The archive index has no search or source/domain filtering.
- The detail page should show the original URL and all locally available representations cleanly.

## Design

### 1. Verified Intake Boundary

Keep the existing callback routes but require the same query signature parameters on `POST /wechat/callback` that WeChat uses for callback delivery. Reject invalid signatures with HTTP 403 before parsing the body.

`IntakeService.ingest(...)` should explicitly no-op for unsupported message types and unauthorized senders. Supported behavior remains:

- allowlisted sender
- `text` message type
- one or more URLs in `Content`

Messages that do not match this scope should not create receipts, links, or captures.

### 2. Richer Capture Artifacts

Promote archive output from "files on disk" to "files plus index metadata":

- `meta.json` stores source URL, final capture status, title when available, capture timestamp, snapshot path, readable path, markdown path, and localized assets
- `assets` table stores one row per downloaded asset with source URL and local path
- Markdown frontmatter includes source URL, original URL, capture status, capture time, title, and local file references

The worker remains filesystem-first for large artifacts, with SQLite holding searchable/indexable facts.

### 3. Snapshot View

Do not introduce a complex browser replay system. Reuse the saved HTML artifact that already exists:

- if static fetch succeeded, snapshot view uses `page.html`
- if browser fallback ran, snapshot view uses `rendered.html`

The detail page shows the snapshot HTML in a dedicated section when present.

### 4. Search and Source Filtering

Keep reader search intentionally thin:

- `q` searches `Entry.original_url`, `Entry.normalized_url`, and title-like metadata stored in `meta.json` when present in the rendered page payload
- `source` filters by URL host/domain

This can be implemented with SQLite predicates over `entries` first. There is no need for full text search in this MVP.

### 5. Local Worker Command

Add a simple CLI entrypoint that repeatedly:

1. opens a database session
2. runs `run_next_capture(...)`
3. sleeps when no pending capture exists

This should be enough for local operation and can be run in a second terminal. It is intentionally not a daemon manager.

## Testing Strategy

- Add intake tests for invalid POST signatures and non-text messages
- Add worker/extractor tests for metadata enrichment and asset row persistence
- Add reader tests for snapshot rendering and search/source filtering
- Add CLI/worker loop tests for polling behavior without requiring a real daemon
- Keep the full suite runnable with `uv run pytest -v`
