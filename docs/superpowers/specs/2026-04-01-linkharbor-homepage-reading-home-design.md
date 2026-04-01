# LinkHarbor Homepage Reading Home Design

## Summary

Redesign the archive homepage at `/` from a plain filter form plus raw link list into a reading-first editorial homepage.

The new homepage should feel like the front page of a personal archive publication:

- title-forward
- summary-led
- image-enhanced when real cover media exists
- low-noise status awareness
- still searchable without looking like an admin console

This is a presentation-layer redesign only. The archive, capture, retry, and media storage pipelines remain unchanged.

## Problem

The current homepage is technically functional but visually weak and structurally flat.

Current issues:

- the page reads like an internal tool instead of a reading surface
- the primary visual affordance is a filter form, not archived content
- entries are shown as bare URLs instead of readable archive items
- source, status, and archive metadata are not organized into a clear card hierarchy
- the homepage does not help the user browse the archive as a collection

For a product whose purpose is offline reading and long-term archiving, this creates the wrong first impression and wastes the archive data already being generated.

## Goals

- Make `/` feel like a reading homepage instead of a management list
- Prioritize article title, summary, and cover image when available
- Preserve search capability without making the page feel form-driven
- Keep status visible but visually secondary
- Keep failed-item operations out of the homepage and inside `/failed`
- Reuse existing archive metadata and readable HTML instead of adding schema complexity
- Preserve responsive behavior on desktop and mobile

## Non-Goals

- No database schema changes
- No changes to capture, extraction, retry, or media replication pipelines
- No homepage retry actions
- No fake placeholder covers
- No introduction of pinned stories, manual curation, or editorial ranking logic
- No separate search page or advanced faceted filtering on the homepage

## User Direction Captured During Brainstorming

The user chose these product directions:

- homepage direction: reading homepage
- card information priority: title + summary + cover
- missing-data strategy: summary may be extracted automatically, cover should be omitted when absent
- status treatment: weak status labels only, no retry actions on `/`

## Recommended Approach

### Approach A: Reading-first editorial homepage

Recommended.

Replace the existing raw list with:

- a lightweight hero section
- one featured story card
- a responsive editorial card grid for the rest of the archive

This best matches the product's reading purpose while staying within existing data constraints.

### Approach B: Beautified archive list

Keep the current list structure and make it prettier with better spacing, typography, and badges.

Pros:

- lowest implementation risk
- minimal template changes

Cons:

- still feels like an internal tool
- does not solve the core complaint that the page is just a search form and a pile of links

### Approach C: Hero plus manually chosen headline story

Use a hero module with a manually selected top story and then a card grid below.

Pros:

- visually strong
- gives the page a magazine-like center of gravity

Cons:

- requires a selection rule or editor workflow not currently present
- introduces ambiguity about which entry should be featured

## Information Architecture

The homepage should have four visible layers.

### 1. Top navigation

Keep navigation simple and low-noise.

- `Archive`
- `Failed`

This can stay in the existing shell, but the visual weight should be lower than the content feed.

### 2. Hero

The hero should establish identity and intent, not act like an admin toolbar.

Contents:

- LinkHarbor title
- short one-line archive description
- one search input for homepage filtering

The search remains useful, but the layout should make it feel like a reading entry point rather than a control panel.

### 3. Featured story

The first visible archive item should be rendered as a larger editorial card.

Contents:

- cover image if present
- title
- summary
- source host
- weak status badge
- archive link

The feature card is chosen by the same ordering the page already uses: newest first among the filtered entries.

### 4. Editorial grid

Remaining entries render as responsive cards.

Contents per card:

- title
- summary if available
- cover image if available
- source host
- weak status badge

Each card should be clickable as a whole so the page reads as a browsing surface instead of a cluster of small links.

## Data Strategy

No new persistent fields are required.

Homepage cards should be assembled in the web layer from existing stored artifacts.

### Title

Priority order:

1. `meta.json["title"]`
2. title inferred from readable HTML, if already available through current display logic
3. fallback to original URL when necessary

### Summary

Summary should be extracted from `readable.html`.

Strategy:

- sanitize readable HTML with the same general safety rules already used for display
- read the first meaningful paragraph-like text block
- normalize whitespace
- truncate to a fixed editorial length suitable for two to three lines

If no good summary exists, omit the summary block entirely.

### Cover image

Cover should be derived from real archive content only.

Strategy:

- inspect the readable HTML
- find the first meaningful `<img>`
- reuse existing local asset rewriting rules so localized assets still resolve

If no image exists, render the card without a cover section.

No synthetic placeholders should be introduced.

### Source host

Show the hostname derived from `original_url`, not the full URL, to reduce noise.

### Status

Statuses such as `success`, `partial_success`, and `failed` should appear as subtle badges.

They are informational only on the homepage.

## Component Design

### Homepage view model

Add a dedicated homepage presentation model in the web layer instead of passing raw `Entry` objects directly into the template.

Each card model should contain:

- `entry_id`
- `entry_url`
- `title`
- `summary`
- `cover_url`
- `source_host`
- `status`

This keeps homepage rendering logic explicit and avoids leaking storage concerns into the template.

### Template structure

`index.html` should be redesigned into:

- hero section
- featured card section
- responsive card grid section

The current filter form and unordered list should be removed.

### Styling direction

The homepage should use an editorial visual language, not a generic SaaS dashboard.

Direction:

- warm archive-paper palette consistent with the existing reader
- stronger typographic contrast between serif titles and sans-serif meta text
- generous spacing
- intentional card hierarchy
- image blocks only where real media exists

The goal is "archive journal" rather than "control panel."

## Interaction Design

- Search remains on the homepage as a single input
- search results stay in the same editorial layout
- homepage cards contain no retry actions
- clicking a card navigates to `/entries/<id>`
- `/failed` remains the place for failed-item management

## Responsive Behavior

Desktop:

- one featured card with larger layout treatment
- multi-column grid for remaining entries

Tablet:

- reduce to two columns when space tightens

Mobile:

- single-column stack
- hero compacts cleanly
- long titles wrap without overflow
- cards remain tappable and readable without tiny controls

## Error Handling And Missing Data

Missing title:

- fall back to URL-derived display text rather than rendering an empty heading

Missing summary:

- omit the summary block

Missing cover:

- render a text-only card

Unreadable or incomplete entries:

- keep them in the list if they match the current filters
- show status as a weak badge only
- do not inject management actions into the reading flow

## Testing Strategy

Add homepage-focused tests that verify behavior rather than implementation details.

Required coverage:

- homepage renders a hero section instead of only a bare list
- homepage still lists entries in the redesigned card layout
- featured card renders for the newest filtered entry
- cards show title text
- cards show summary when readable text is available
- cards omit summary block when no summary is available
- cards show cover image when readable HTML contains an image
- cards omit cover block when no image exists
- cards display source host instead of full raw URL as the main visible source label
- cards render weak status badges
- homepage does not render retry buttons
- search still filters entries while preserving the new layout

Regression boundaries:

- entry detail page behavior must not regress
- failed page behavior must not regress
- existing asset URL rewriting must continue to work

## Files Expected To Change

- `src/linkharbor/web/routes.py`
  Responsibility: build homepage view models, derive summaries and cover URLs, preserve search behavior
- `src/linkharbor/templates/index.html`
  Responsibility: replace list layout with hero, featured card, and editorial grid
- `src/linkharbor/static/app.css`
  Responsibility: add homepage editorial styling and responsive layout rules
- `tests/web/test_reader.py`
  Responsibility: add homepage redesign coverage

## Success Criteria

This redesign is successful when:

- the homepage no longer feels like a raw admin list
- archived items read like browsable content cards
- title, summary, and real cover media are prioritized when available
- homepage search remains usable
- operational controls stay out of the reading homepage
- the redesign passes automated regression tests without affecting entry detail or failed-page behavior
