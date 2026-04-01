# LinkHarbor Homepage Reading Home Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Redesign `/` into a reading-first archive homepage with a hero, featured story, and editorial card grid while keeping `/failed` as the operational failure-management surface.

**Architecture:** Keep all changes in the web layer. Build homepage card view models from existing archive artifacts in `web/routes.py`, split the current shared list template so `/failed` keeps its management affordances, then replace the homepage markup and CSS with an editorial layout that gracefully handles missing summaries and covers.

**Tech Stack:** Python 3.11+, FastAPI, Jinja2, BeautifulSoup, pytest

---

## Planned File Changes

- Modify: `tests/web/test_reader.py`
  Responsibility: add failing homepage redesign tests and preserve `/failed` regressions
- Modify: `src/linkharbor/web/routes.py`
  Responsibility: build homepage presentation models, derive summary/cover/source metadata, and route `/failed` to a dedicated template
- Modify: `src/linkharbor/templates/index.html`
  Responsibility: replace the raw filter/list view with hero, featured story, and editorial grid markup
- Create: `src/linkharbor/templates/failed.html`
  Responsibility: preserve the existing failed-entry list, error text, and retry action after the homepage template split
- Modify: `src/linkharbor/templates/layout.html`
  Responsibility: provide lightweight navigation hooks and active-page context for the redesigned homepage shell
- Modify: `src/linkharbor/static/app.css`
  Responsibility: add homepage editorial styling, failed-page list styling, navigation styling, and responsive rules

### Task 1: Lock The Homepage And Failed-Page Behavior With Red Tests

**Files:**
- Modify: `tests/web/test_reader.py`

- [ ] **Step 1: Add a failing homepage layout test for the new reading-home structure**

```python
def test_archive_index_uses_reading_home_layout(test_client, seeded_entry):
    response = test_client.get("/")

    assert response.status_code == 200
    assert 'class="home-hero"' in response.text
    assert 'class="home-feature"' in response.text
    assert 'class="story-grid"' in response.text
    assert 'name="q"' in response.text
    assert 'name="source"' not in response.text
```

- [ ] **Step 2: Run the new homepage layout test and verify it fails for the current form-plus-list template**

Run: `~/.local/bin/uv run pytest tests/web/test_reader.py::test_archive_index_uses_reading_home_layout -q`
Expected: FAIL because `/` still renders the old `panel` form and unordered list

- [ ] **Step 3: Add a failing homepage content test for featured card metadata and weak status presentation**

```python
def test_archive_index_renders_featured_story_summary_cover_and_source_host(
    test_client, session, settings, seeded_entry
):
    entry = Entry(
        original_url="https://news.example.com/feature",
        normalized_url="https://news.example.com/feature",
        status="partial_success",
    )
    session.add(entry)
    session.commit()
    _write_archive(
        settings,
        entry.id,
        title="Feature story",
        readable_html=(
            '<article><img src="assets/cover.png" alt="cover">'
            '<p>Lead paragraph for the featured story that should surface on the homepage.</p>'
            "</article>"
        ),
    )

    response = test_client.get("/")

    assert response.status_code == 200
    assert "Feature story" in response.text
    assert "Lead paragraph for the featured story" in response.text
    assert f'src="/archive/{entry.id}/assets/cover.png"' in response.text
    assert "news.example.com" in response.text
    assert "partial_success" in response.text
    assert 'action="/entries/' not in response.text
```

- [ ] **Step 4: Run the featured-story test and verify it fails because homepage cards do not exist yet**

Run: `~/.local/bin/uv run pytest tests/web/test_reader.py::test_archive_index_renders_featured_story_summary_cover_and_source_host -q`
Expected: FAIL because the current homepage only renders raw entry URLs

- [ ] **Step 5: Add a failing fallback test for entries without summary or cover**

```python
def test_archive_index_omits_summary_and_cover_blocks_when_missing(
    test_client, session, settings
):
    entry = Entry(
        original_url="https://plain.example.com/post",
        normalized_url="https://plain.example.com/post",
        status="success",
    )
    session.add(entry)
    session.commit()
    _write_archive(
        settings,
        entry.id,
        title="Plain story",
        readable_html="<article><h1>Plain story</h1></article>",
    )

    response = test_client.get("/")

    assert response.status_code == 200
    assert "Plain story" in response.text
    assert 'class="story-card-summary"' not in response.text
    assert 'class="story-card-media"' not in response.text
```

- [ ] **Step 6: Run the fallback test and verify it fails because the homepage has no card-level conditional markup**

Run: `~/.local/bin/uv run pytest tests/web/test_reader.py::test_archive_index_omits_summary_and_cover_blocks_when_missing -q`
Expected: FAIL because the homepage does not render structured story cards yet

- [ ] **Step 7: Add a failing regression test that `/failed` still shows retry controls after the template split**

```python
def test_failed_view_keeps_retry_controls_after_homepage_redesign(test_client, failed_capture):
    response = test_client.get("/failed")

    assert response.status_code == 200
    assert f'action="/entries/{failed_capture.entry_id}/retry"' in response.text
    assert "boom" in response.text
    assert 'class="failed-list"' in response.text
```

- [ ] **Step 8: Run the failed-page regression test and verify it fails before a dedicated failed template exists**

Run: `~/.local/bin/uv run pytest tests/web/test_reader.py::test_failed_view_keeps_retry_controls_after_homepage_redesign -q`
Expected: FAIL because `/failed` still uses the homepage template and has no dedicated failed-page structure

- [ ] **Step 9: Commit the red-test slice once all four tests fail for the expected reasons**

```bash
git add tests/web/test_reader.py
git commit -m "test: cover homepage reading home redesign"
```

### Task 2: Build Homepage Presentation Helpers In The Web Layer

**Files:**
- Modify: `src/linkharbor/web/routes.py`

- [ ] **Step 1: Add a focused homepage card view model and helper constants near the top of `web/routes.py`**

```python
from dataclasses import dataclass


HOME_SUMMARY_MAX_CHARS = 220


@dataclass(slots=True)
class HomeEntryCard:
    entry_id: int
    entry_url: str
    title: str
    summary: str | None
    cover_url: str | None
    source_host: str
    status: str
```

- [ ] **Step 2: Add helper functions to derive homepage summary text from readable HTML**

```python
def _extract_home_summary(readable_html: str) -> str | None:
    sanitized = _sanitize_display_html(readable_html)
    soup = BeautifulSoup(f"<article>{sanitized}</article>", "html.parser")
    for node in soup.find_all(["p", "blockquote", "li"]):
        text = _normalize_home_text(node.get_text(" ", strip=True))
        if len(text) >= 40:
            return _truncate_home_summary(text)
    return None
```

- [ ] **Step 3: Add helper functions to derive the first usable cover image and rewrite local asset URLs**

```python
def _extract_home_cover_url(readable_html: str, *, entry_id: int) -> str | None:
    sanitized = _sanitize_display_html(readable_html, entry_id=entry_id)
    soup = BeautifulSoup(f"<article>{sanitized}</article>", "html.parser")
    image = soup.find("img", src=True)
    return image.get("src") if image is not None else None
```

- [ ] **Step 4: Add a helper that assembles one `HomeEntryCard` from an `Entry` plus archive metadata**

```python
def _build_home_entry_card(settings: Settings, entry: Entry) -> HomeEntryCard:
    metadata = _load_entry_metadata(settings.archive_root, entry.id)
    readable_html = _load_archive_text(settings.archive_root, entry.id, "readable.html")
    return HomeEntryCard(
        entry_id=entry.id,
        entry_url=f"/entries/{entry.id}",
        title=metadata.get("title") or entry.original_url,
        summary=_extract_home_summary(readable_html),
        cover_url=_extract_home_cover_url(readable_html, entry_id=entry.id),
        source_host=urlsplit(entry.original_url).netloc or entry.original_url,
        status=entry.status,
    )
```

- [ ] **Step 5: Update `archive_index()` to build filtered homepage cards and split featured vs grid items**

```python
cards = [_build_home_entry_card(settings, entry) for entry in filtered_entries]
featured_card = cards[0] if cards else None
story_cards = cards[1:] if len(cards) > 1 else []
```

- [ ] **Step 6: Update `failed_entries()` to stop rendering `index.html` and instead send a dedicated failed-page context**

```python
return templates.TemplateResponse(
    request,
    "failed.html",
    {
        "entries": filtered_entries,
        "title": "Failed",
        "q": query,
        "source": source,
        "failed_details": failed_details,
        "active_nav": "failed",
    },
)
```

- [ ] **Step 7: Run the four new homepage/failed tests and verify the failures move from route data gaps toward missing template markup**

Run: `~/.local/bin/uv run pytest tests/web/test_reader.py -q -k "reading_home_layout or featured_story_summary_cover or omits_summary_and_cover or keeps_retry_controls_after_homepage_redesign"`
Expected: still FAIL, but now because templates/CSS do not yet render the new structures

- [ ] **Step 8: Commit the route-helper slice**

```bash
git add src/linkharbor/web/routes.py
git commit -m "feat: build homepage reading card view models"
```

### Task 3: Split The Homepage And Failed Templates

**Files:**
- Modify: `src/linkharbor/templates/index.html`
- Create: `src/linkharbor/templates/failed.html`
- Modify: `src/linkharbor/templates/layout.html`

- [ ] **Step 1: Replace the current homepage template with hero, featured-card, and card-grid markup**

```html
{% extends "layout.html" %}

{% block content %}
<section class="home-hero">
  <p class="home-kicker">Personal Archive</p>
  <h1 class="home-title">LinkHarbor</h1>
  <p class="home-dek">A reading-first inbox for archived links, snapshots, and long-form notes.</p>
  <form method="get" class="home-search">
    <input type="search" name="q" value="{{ q or '' }}" placeholder="Search archived stories">
    <button type="submit">Search</button>
  </form>
</section>
{% if featured_card %}
<article class="home-feature">
  <a href="{{ featured_card.entry_url }}" class="home-feature-link">
    ...
  </a>
</article>
{% endif %}
<section class="story-grid">
  ...
</section>
{% endblock %}
```

- [ ] **Step 2: Create `failed.html` by moving the old operational list and retry action out of the homepage template**

```html
{% extends "layout.html" %}

{% block content %}
<h1>{{ title }}</h1>
<form method="get" class="panel">
  <label>
    Search
    <input type="search" name="q" value="{{ q or '' }}">
  </label>
  <label>
    Source
    <input type="search" name="source" value="{{ source or '' }}">
  </label>
  <button type="submit">Filter</button>
</form>
<ul class="failed-list">
  ...
</ul>
{% endblock %}
```

- [ ] **Step 3: Add lightweight active-navigation hooks in `layout.html`**

```html
<aside class="sidebar">
  <a href="/" class="{{ 'is-active' if active_nav == 'archive' else '' }}">Archive</a>
  <a href="/failed" class="{{ 'is-active' if active_nav == 'failed' else '' }}">Failed</a>
</aside>
```

- [ ] **Step 4: Ensure `archive_index()` passes `active_nav="archive"` and the homepage card collections to the template**

```python
return templates.TemplateResponse(
    request,
    "index.html",
    {
        "featured_card": featured_card,
        "story_cards": story_cards,
        "q": query,
        "active_nav": "archive",
    },
)
```

- [ ] **Step 5: Run the focused homepage and failed-page tests again and verify the new markup makes them pass before CSS refinement**

Run: `~/.local/bin/uv run pytest tests/web/test_reader.py -q -k "reading_home_layout or featured_story_summary_cover or omits_summary_and_cover or keeps_retry_controls_after_homepage_redesign"`
Expected: PASS

- [ ] **Step 6: Commit the template-split slice**

```bash
git add src/linkharbor/templates/index.html src/linkharbor/templates/failed.html src/linkharbor/templates/layout.html src/linkharbor/web/routes.py
git commit -m "feat: split homepage and failed archive templates"
```

### Task 4: Add Editorial Homepage Styling And Responsive Layout

**Files:**
- Modify: `src/linkharbor/static/app.css`
- Modify: `tests/web/test_reader.py`

- [ ] **Step 1: Add a failing homepage style smoke test that guards the new class names used by the editorial layout**

```python
def test_archive_index_uses_editorial_card_class_names(test_client, seeded_entry):
    response = test_client.get("/")

    assert response.status_code == 200
    assert 'class="home-title"' in response.text
    assert 'class="story-card"' in response.text
    assert 'class="story-card-status"' in response.text
```

- [ ] **Step 2: Run the new smoke test and verify it fails until the final template class names and CSS contract are stable**

Run: `~/.local/bin/uv run pytest tests/web/test_reader.py::test_archive_index_uses_editorial_card_class_names -q`
Expected: FAIL if the class contract is still incomplete

- [ ] **Step 3: Implement homepage editorial styles in `app.css`**

```css
.home-hero {
  display: grid;
  gap: 18px;
  padding: 40px 0 32px;
}

.home-feature,
.story-card {
  border: 1px solid #ddd4c1;
  border-radius: 24px;
  background: linear-gradient(180deg, rgba(255,255,255,0.92), rgba(251,246,236,0.98));
  overflow: hidden;
}

.story-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 20px;
}
```

- [ ] **Step 4: Add responsive breakpoints for tablet and mobile without disturbing the existing reader-page styles**

```css
@media (max-width: 1100px) {
  .story-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 900px) {
  .home-feature-link,
  .story-card-link {
    display: block;
  }
}
```

- [ ] **Step 5: Re-run the editorial class-name test and the broader homepage test subset**

Run: `~/.local/bin/uv run pytest tests/web/test_reader.py -q -k "archive_index and not filters_by_source"`
Expected: PASS

- [ ] **Step 6: Commit the homepage styling slice**

```bash
git add src/linkharbor/static/app.css tests/web/test_reader.py
git commit -m "feat: style homepage as reading-first archive"
```

### Task 5: Full Verification And Manual Check

**Files:**
- Verify only

- [ ] **Step 1: Run the full reader/web test file**

Run: `~/.local/bin/uv run pytest tests/web/test_reader.py -q`
Expected: PASS

- [ ] **Step 2: Run the full project test suite**

Run: `~/.local/bin/uv run pytest -q`
Expected: PASS

- [ ] **Step 3: Start the app locally and verify the homepage visually**

Run: `~/.local/bin/uv run uvicorn --app-dir src linkharbor.main:app --reload`
Expected: app starts cleanly and `http://127.0.0.1:8000/` shows the hero, featured story, and editorial card grid while `/failed` still shows retry controls

- [ ] **Step 4: Summarize any remaining visual polish gaps instead of broadening scope**

- [ ] **Step 5: Commit final verification-safe adjustments if any are required**

```bash
git add src/linkharbor/web/routes.py src/linkharbor/templates/index.html src/linkharbor/templates/failed.html src/linkharbor/templates/layout.html src/linkharbor/static/app.css tests/web/test_reader.py
git commit -m "feat: ship homepage reading home redesign"
```
