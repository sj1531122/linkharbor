# WeChat Offline Archive MVP Design

Date: 2026-03-25

## Summary

Build a personal-use MVP that accepts links sent from WeChat into a dedicated WeChat service account, archives the linked content offline, and provides a local reading system for the archived content.

The product does not start as a FlowUs-style editor or workspace. It starts as a personal archive inbox:

`WeChat service account intake -> message callback -> capture job -> offline archive -> local reading app`

## Goal

Allow the user to send a link to a dedicated WeChat service account and reliably preserve that content in a self-hosted local system for later reading.

The system should preserve:

- The original link
- The message receipt record
- An offline page snapshot
- A cleaned readable content version
- Local copies of important assets such as images
- Searchable metadata and capture status

## Non-Goals

The MVP will not include:

- A block editor or FlowUs/Notion-style page builder
- Collaboration, comments, sharing, or permissions
- AI summary, tagging, Q&A, or extraction workflows
- Mobile app, mini program, or desktop client
- Perfect offline fidelity for every website
- Complex dashboards, tasks, or project management features

## Product Scope

### User Flow

1. The user sends a text message containing one or more URLs to a dedicated WeChat service account.
2. WeChat pushes the message to the system via callback.
3. The system verifies the callback, extracts URLs, and creates capture jobs.
4. Each job fetches the target page, saves an offline snapshot, extracts readable content, downloads local assets, and records the result.
5. The user opens a local web app to browse, search, and read captured entries.

### Success Criteria

The MVP is successful if:

- Links sent through WeChat are not silently lost
- Common web pages and WeChat articles can usually be archived offline
- Failed captures remain visible and retryable
- The user can later read either a clean version or a snapshot version locally

## Approaches Considered

### Approach A: Dedicated personal WeChat account with unofficial automation

Pros:

- Closest to a zero-friction inbox
- Fastest path to a private MVP

Cons:

- Depends on unofficial integration
- Stability risk when the desktop client changes

### Approach B: Official service account intake

Pros:

- Official message callback path
- Clear long-term maintenance path
- Better foundation if the system later expands

Cons:

- Requires account setup and callback configuration
- More setup overhead than unofficial automation

### Approach C: WeChat as a light handoff, web app as the true entry

Pros:

- Simplest technical implementation
- Lowest capture system complexity

Cons:

- Loses the desired "send it and forget it" experience

### Recommendation

Use Approach B.

Reasoning:

- The user explicitly chose the official route after reviewing the tradeoff
- The MVP remains focused on intake and archiving instead of fighting unofficial automation
- The official callback model is sufficient for a personal archive inbox

## System Architecture

### High-Level Modules

1. WeChat Intake
2. Callback Receiver
3. Capture Orchestrator
4. Content Fetcher
5. Snapshot Builder
6. Readable Extractor
7. Storage Layer
8. Local Reading App

### Deployment Boundary

The WeChat callback receiver must be reachable from the public internet.

For the MVP, this is satisfied by one of these deployment shapes:

- Run the backend on a public VPS and store archives there
- Run the backend on the user's machine and expose only the callback/API entry through a stable tunnel or reverse proxy

Planning assumes:

- The backend has a stable public callback URL for WeChat verification and message delivery
- Archive files and SQLite may still live on the user's own machine if tunnel-based exposure is used
- Public ingress reliability is a first-class requirement

### Data Flow

1. WeChat sends a callback containing the user message.
2. The receiver verifies the request and stores the raw message record.
3. The system extracts one or more URLs from the message body.
4. A capture job is created for each normalized URL.
5. The fetcher requests the page and optional rendered output.
6. The snapshot builder stores an offline version of the page.
7. The readable extractor creates a clean article version and a Markdown export.
8. Metadata, capture status, and file locations are written to SQLite.
9. The reading app serves list and detail views from SQLite and local files.

## Intake and Capture Rules

### Message Scope

The MVP only processes:

- Text messages sent by the allowlisted sender account to the dedicated intake account
- Messages containing one or more URLs

The MVP does not process:

- Images, voice messages, files, or rich interactive message types
- Forwarded file payloads without URLs
- Group workflows or multi-user workflows

The MVP must support a sender allowlist so only the intended personal sender account triggers archive jobs.

### URL Handling

- A message containing multiple URLs creates multiple capture jobs
- URLs are normalized before deduplication
- A repeated URL creates a new receipt record but should reuse existing archived content when possible
- Redirect targets and canonical URLs should be recorded when available

### Capture Result States

1. `success`
   Readable content and snapshot both saved
2. `partial_success`
   At least one durable offline representation saved, but extraction or assets are incomplete
3. `failed`
   Original link, receipt record, and failure details saved for retry

### Capture Priority

Order of priority:

1. Do not lose the link
2. Save at least one offline representation
3. Produce a clean readable view
4. Improve visual fidelity where feasible

## Storage Design

### SQLite Responsibilities

SQLite stores indexable and operational data:

- Raw message records
- Entries
- Capture attempts
- Asset manifests
- Status and retry state
- Searchable metadata

SQLite should not be the primary store for large offline page bodies or binary assets.

### Filesystem Responsibilities

Filesystem stores durable archive artifacts.

Suggested layout:

```text
archive/
  2026/
    03/
      <entry-id>/
        original-url.txt
        meta.json
        page.html
        snapshot.mhtml
        readable.html
        content.md
        assets/
```

The exact file set may vary by capture result. For example, some entries may have `page.html` without `snapshot.mhtml`, or vice versa.

### Markdown Export

Markdown is a portability layer, not the primary storage system.

Use it to support:

- Reading in external tools such as Obsidian or VS Code
- Grep-friendly local search
- Simple backup and migration

Each Markdown file should include frontmatter or equivalent metadata containing:

- Title
- Source
- Original URL
- Capture time
- Capture status
- Local file references

## Reading App

### Core Views

The local reading app should remain thin in the MVP.

Required views:

- Inbox/archive list
- Entry detail view
- Failed captures view
- Search and source filtering

### Entry Detail Tabs

Each entry should expose these modes when available:

- Readable view
- Snapshot view
- Markdown view
- Metadata view

The user should be able to open the original URL as a reference, but the primary reading experience is local.

## Recommended Tech Stack

### Preferred Stack

- Backend: `FastAPI`
- Fetch/render: `httpx` plus `Playwright`
- Readable extraction: `trafilatura` or `readability-lxml`
- Storage: `SQLite` plus local filesystem
- UI: thin local web app, either server-rendered templates or a lightweight SPA

### Why This Stack

- Python has strong libraries for HTML processing, file handling, and extraction
- Playwright provides a practical fallback for dynamic or JavaScript-rendered pages
- SQLite is sufficient for a personal archive MVP
- A thin web UI keeps the focus on capture quality rather than product chrome

## Failure Handling

The system must preserve observable failure states.

For every failed capture, store:

- Original URL
- Receipt timestamp
- Source account
- Failure reason
- Retry count
- Last attempted timestamp

The UI must show failed items and allow manual retry.

## Testing Strategy

The MVP must be verified with representative cases:

1. A normal article URL
2. A WeChat public article URL
3. A JavaScript-heavy page requiring browser rendering
4. A duplicate URL
5. A dead, blocked, or access-limited URL

Expected outcomes:

- Successful captures create local files and searchable records
- Partial captures still preserve a durable offline artifact
- Failed captures remain visible and retryable

## Risks

### WeChat Intake Friction

The official intake flow may still be slightly less convenient than a personal-chat workflow. This is acceptable in exchange for a more stable integration path.

### Anti-Bot and Login Walls

Some sites will fail due to access controls, login requirements, or bot defenses. The MVP must tolerate this and preserve failure records instead of pretending the archive succeeded.

### Offline Fidelity Limits

Embedded media, third-party scripts, and complex layouts may not archive cleanly. The readable view is more important than perfect reproduction.

### URL Normalization Complexity

Different short links, tracking parameters, or redirect chains may represent the same content. Normalization should be good enough for common cases, not perfect for every source in the MVP.

### Public Callback Operations

The callback path depends on a stable public URL, signature verification, and ingress operations that can fail if DNS, tunnel settings, or certificates change. The implementation plan must treat callback reliability as core scope.

## Open Decisions Kept Intentionally Narrow

These choices are left for the implementation plan, not widened into product scope:

- Exact schema naming and migration tooling
- Exact UI framework choice if the backend already serves the required views
- Whether snapshot format is HTML-first, MHTML-first, or dual-mode by default

These are planning details. They should not change the MVP scope.

## References

- WeChat service account quick start: https://developers.weixin.qq.com/doc/service/guide/dev/start.html
- WeChat service account standard message receiving: https://developers.weixin.qq.com/doc/service/guide/product/message/Receiving_standard_messages.html
- WeCom message push configuration reference used for alternative comparison: https://developer.work.weixin.qq.com/document/path/91770
