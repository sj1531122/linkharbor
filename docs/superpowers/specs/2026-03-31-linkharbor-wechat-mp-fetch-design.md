# LinkHarbor WeChat MP Dedicated Fetch Design

## Summary

Add a dedicated fetch path for `mp.weixin.qq.com` articles so LinkHarbor can recover real article content when the current anonymous fetch path only captures WeChat risk-control pages such as `环境异常` or `完成验证后即可继续访问`.

The design keeps the existing generic archive pipeline as the default for all URLs. It only adds WeChat-specific behavior for public-account article links and only after the normal fetch result is recognized as blocked or degraded.

## Problem

Current behavior is acceptable for many general web pages but unstable for WeChat public-account articles.

Observed local capture evidence shows that:

- the URL is reachable
- the fetcher stores an HTML snapshot successfully
- the extractor receives a WeChat anti-bot page instead of article content
- the final archive contains warning text rather than the article body

This means the missing piece is not the reader or the extractor in isolation. The main gap is a reliable way to obtain article HTML when anonymous requests are challenged by WeChat.

## Goals

- Preserve the current generic fetch flow for non-WeChat URLs.
- Add a WeChat-specific retry path for `mp.weixin.qq.com/s` article URLs.
- Detect common WeChat risk-control or verification pages before extraction.
- Allow the operator to provide locally obtained WeChat article credentials.
- Re-fetch the blocked article with those credentials and continue through the normal archive pipeline.
- Surface clear metadata and error states when a WeChat article needs credentials but none are configured or valid.

## Non-Goals

- No attempt to build a full WeChat article management platform.
- No support for account search, article list crawling, comments export, read-count export, or RSS generation.
- No automatic mitmproxy orchestration inside LinkHarbor in the first phase.
- No rewriting of the extractor into a WeChat-only parser.
- No dependency on a separate external service at runtime.

## Approaches Considered

### Approach A: Keep improving generic extraction only

This is insufficient. The local sample already proves the extractor can only work with the HTML it receives. If the HTML itself is a verification page, better extraction heuristics will not recover the article.

### Approach B: Integrate a full external product

Projects such as `wechat-article-exporter`, `wxdown-service`, `we-mp-rss`, and `Wechat2RSS` show proven ways to handle WeChat content, but importing one whole system would add a second product model, second storage model, and unrelated features that do not fit LinkHarbor's focused archive pipeline.

### Approach C: Add a dedicated `mp.weixin.qq.com` fetch path

Recommended.

Borrow the stable idea from the open-source ecosystem: use operator-supplied WeChat credentials obtained from a local browsing/proxy workflow, but keep the implementation inside LinkHarbor's existing fetcher and worker pipeline. This gives the project a focused fix for the current failure mode without importing a separate platform.

## External Reference Model

The strongest reference pair is:

- `wechat-article/wechat-article-exporter`
- `wechat-article/wxdown-service`

Relevant takeaways:

- reliable article recovery usually depends on valid WeChat session material rather than anonymous requests
- a local operator workflow can harvest fresh credentials when needed
- those credentials can be scoped to a specific public account or article context

LinkHarbor should reuse that principle, not their full product surface.

## Proposed Design

### 1. URL detection

Add a small WeChat URL detector in the archive fetch layer.

It should recognize at least:

- host `mp.weixin.qq.com`
- article path `/s`

The dedicated path should only run for those URLs.

### 2. Block-page detection

Add a classifier for fetched WeChat HTML that detects common challenge pages.

Initial detection should rely on stable signals from the HTML text and document structure, for example:

- `环境异常`
- `完成验证后即可继续访问`
- `去验证`
- missing article container together with verification text

This classifier should be conservative. False positives are worse than false negatives because they would force unnecessary credentialed fetches.

### 3. Credential model

Add operator-configurable WeChat fetch credentials to settings.

First phase design:

- support a single configured credential payload
- store it in `.env`
- parse it into a typed config model

The credential payload should be sufficient to issue a browser-like request to a WeChat article page. The exact field set should be finalized during planning based on what the implementation needs, but the design assumes at least cookie/header material captured from a real session.

This first phase intentionally avoids building a credential database or multi-account UI.

### 4. Dedicated WeChat fetcher

Add a dedicated fetch function for WeChat article pages.

Expected behavior:

1. Try the existing generic static fetch.
2. If the URL is not WeChat, keep the current logic.
3. If the URL is WeChat and the returned HTML looks like a real article, keep the current logic.
4. If the URL is WeChat and the returned HTML looks blocked:
   - if configured credentials are present, retry with WeChat-specific headers/cookies
   - if credentialed fetch succeeds with article HTML, store that snapshot and proceed
   - if credentials are missing or invalid, return a clear degraded result rather than a misleading "success"
5. Keep Playwright fallback available as a final generic fallback, but do not treat a captured verification page as a true success.

### 5. Result semantics

Refine capture result semantics for WeChat cases.

Desired outcomes:

- `success`: real article HTML obtained
- `partial_success`: an HTML snapshot exists but content is degraded or blocked
- `failed`: unrecoverable fetch exception

Metadata should explain why a WeChat page is degraded, for example:

- `wechat_blocked: true`
- `wechat_credentials_used: true|false`
- `wechat_fetch_reason: missing_credentials | blocked_after_retry | credential_retry_succeeded`

### 6. Extraction compatibility

Do not fork the extraction pipeline for phase one.

Once the dedicated fetcher obtains real article HTML, continue using:

- the existing snapshot storage
- the existing extractor
- the existing asset localization path
- the existing worker and reader

This limits blast radius and keeps the change focused on fetch correctness.

## Components

### Settings

Extend [config.py](/home/sylar/Desktop/codex/flowus/src/linkharbor/config.py) with a WeChat article credential setting and any helper parsing needed for structured env input.

### Fetcher

Refactor [fetcher.py](/home/sylar/Desktop/codex/flowus/src/linkharbor/archive/fetcher.py) so URL-specific logic is explicit instead of buried in one linear function.

Likely structure:

- generic static fetch helper
- WeChat article URL detector
- WeChat block-page detector
- WeChat credentialed fetch helper
- main orchestration function that decides which path to use

### Worker

[worker.py](/home/sylar/Desktop/codex/flowus/src/linkharbor/archive/worker.py) should remain mostly unchanged, but it must preserve richer metadata written by the fetcher and continue to degrade captures correctly when downstream extraction still fails.

### Tests

Add focused tests around fetcher decision-making and worker metadata propagation.

## Data Flow

1. User sends a WeChat article URL through the existing intake path.
2. Entry and pending capture are created as today.
3. Worker picks up the capture.
4. Fetcher recognizes the URL as a WeChat article.
5. Generic fetch runs first.
6. If returned HTML is blocked:
   - fetcher retries with configured WeChat credentials
7. Fetcher writes snapshot HTML and metadata.
8. Worker runs the existing extractor on the final HTML snapshot.
9. Reader renders the resulting archive as today.

## Error Handling

The design must distinguish these cases:

- blocked page with no credentials configured
- blocked page with malformed credentials
- blocked page with configured credentials that are expired or rejected
- credentialed fetch succeeds but extraction still fails
- non-WeChat fetch failures that should keep current behavior

Operator-visible failure text should help debugging without implying the article was archived successfully.

## Security and Operations

- Credentials are sensitive and must be treated like secrets.
- The first phase keeps them in local `.env` only and does not expose them in the web UI.
- Logs must not print raw cookie values or full credential payloads.
- Metadata may record whether credentials were used, but not the secret values themselves.

## Testing Strategy

Minimum required coverage:

- detect WeChat article URLs correctly
- detect blocked WeChat HTML correctly
- keep normal success path when WeChat HTML already contains article content
- retry with credentials when blocked HTML is detected
- degrade clearly when credentials are absent
- degrade clearly when credentialed retry still returns blocked HTML
- preserve current behavior for non-WeChat URLs
- worker continues to write archive metadata consistently

Prefer fetcher unit tests with mocked HTTP responses over end-to-end network tests.

## Rollout

Phase 1:

- ship operator-supplied single-credential support
- validate with one real WeChat article that currently fails anonymously

Phase 2, only if needed later:

- multi-credential rotation
- local helper tooling for credential capture/import
- richer WeChat-specific extraction improvements

## Success Criteria

This design is successful when:

- a previously blocked `mp.weixin.qq.com` article can be archived with real body content using locally supplied credentials
- the same code path does not regress current non-WeChat captures
- blocked WeChat articles without valid credentials are marked clearly as degraded rather than misleadingly successful
