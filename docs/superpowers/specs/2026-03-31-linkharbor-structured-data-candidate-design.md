# LinkHarbor Structured Data Candidate Design

Date: 2026-03-31

## Summary

Add a new generic `structured-data` readable candidate to LinkHarbor's extraction pipeline so JavaScript-heavy pages can still produce a usable archive body when the visible DOM is mostly shell markup.

This iteration targets a pragmatic MVP outcome:

- extract a readable `title + summary + primary image`
- stay generic across sites
- avoid site-specific field mappings or extractor plugins

## Goals

- Improve extraction quality for JS-heavy pages whose useful content lives in JSON rather than visible DOM
- Keep the pipeline generic and candidate-based
- Reuse the existing scoring and archive pipeline instead of branching the output path
- Avoid regressing current DOM, metadata, and image-localization behavior

## Non-Goals

- No site-specific parser logic
- No JavaScript execution or browser replay
- No LLM-based extraction
- No replacement of the existing `trafilatura` / `readability-lxml` baseline
- No attempt in this iteration to fully reconstruct rich long-form bodies from arbitrary app state

## Current Gap

The current extraction pipeline now handles:

- `trafilatura`
- `readability-lxml`
- cleaned DOM candidate
- metadata candidate from `title` / `meta description` / `og:image`

That already prevents many noisy pages from degrading into footer or legal boilerplate. But on some pages the visible DOM still does not contain the article body, while inline JSON contains richer structured content than standard metadata.

In those cases, the current metadata candidate is often only good enough to produce a short title/summary fallback. We need one more generic candidate source that can read structured page data without introducing site-specific parsing.

## Proposed Design

### 1. Add a New Candidate Source

Extend the readable candidate pool with a new `structured-data` candidate.

The candidate should be built from:

- `application/ld+json` scripts
- generic inline `script` blocks that contain parseable JSON objects or arrays

This candidate should compete with the existing candidates through the same scoring path. It should not bypass candidate selection.

### 2. Supported Sources

#### A. JSON-LD

Always inspect `script[type="application/ld+json"]`.

Parse:

- single objects
- arrays of objects

Recursively walk the resulting data and inspect nested objects for content-like fields.

#### B. Generic Inline Script JSON

Inspect ordinary `script` tags only when they are text-bearing and reasonably sized.

The parser should:

- first try parsing the whole script body as JSON
- if that fails, scan for JSON object or array substrings that can be parsed safely
- stop after a bounded number of parsed objects to avoid pathological runtime on huge scripts

This should remain generic. Do not key off site-specific variable names like a specific platform's global state object.

## Content Object Recognition

Treat an object as content-like only if it exposes a plausible combination of these field families:

- title-like:
  - `title`
  - `headline`
  - `name`
- text-like:
  - `description`
  - `desc`
  - `summary`
  - `content`
  - `articleBody`
  - `text`
- image-like:
  - `image`
  - `images`
  - `imageUrl`
  - `thumbnail`
  - `cover`

The object does not need every family, but it must contain enough human-readable content to beat the existing metadata candidate.

## Candidate Assembly

For each accepted content-like object:

- choose the best human-readable title
- choose the longest summary/body-like text that looks like natural language
- choose the first usable image URL

Normalize the result into the same HTML shape used by the current metadata candidate:

```html
<article>
  <h1>...</h1>
  <p>...</p>
  <img src="...">
</article>
```

This keeps downstream behavior stable:

- candidate scoring
- image localization
- markdown generation

## Quality Gates And Risk Controls

### Object Rejection Rules

Reject objects that are clearly config-like or telemetry-like. Signals include:

- keys such as `token`, `appId`, `csrf`, `experiment`, `featureFlag`, `analytics`, `route`
- values dominated by IDs, URLs, or numbers
- very short text with no meaningful natural-language content

### Scan Limits

Bound the work per page:

- recursion depth cap
- script count cap
- parsed object count cap
- script length cap for substring scanning

This prevents giant bundles from turning archive extraction into an unbounded parse pass.

### Candidate Discipline

The new structured-data output remains just another candidate.

That means:

- strong DOM candidates still win when they contain better readable content
- metadata still wins when structured data is too weak or noisy
- the new candidate mainly helps when DOM-based extractors miss the useful content entirely

## Testing Strategy

Add regression tests for:

1. `application/ld+json` with `headline/articleBody/image`
   - expected: structured-data candidate is selected
2. generic inline script JSON with title/summary/image fields
   - expected: title, summary, and image appear in readable output
3. config-only inline JSON
   - expected: no readable candidate is built from it
4. candidate priority
   - expected: structured-data beats plain metadata when it is more complete
5. existing extractor behavior
   - expected: current simple article, noisy page cleanup, and image handling still stay green

## Expected Outcome

After this change, pages whose visible DOM is mostly shell markup but whose scripts contain content data should archive as a useful fallback summary instead of degrading to legal/footer text or thin metadata alone.
