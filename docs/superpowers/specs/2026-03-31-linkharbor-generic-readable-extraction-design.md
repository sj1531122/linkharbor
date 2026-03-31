# LinkHarbor Generic Readable Extraction Design

Date: 2026-03-31

## Summary

Improve LinkHarbor's readable extraction so it works better across general web pages, with WeChat public-account articles as the highest-priority target, without hard-coding site-specific extractors.

The current pipeline is too eager to fall back to the original page HTML when extracted candidates miss images. On noisy or JavaScript-heavy pages this causes readable output to degrade into whole-page chrome, legal boilerplate, recommendation blocks, and tracking-heavy markup.

## Goals

- Keep extraction generic instead of building a one-off parser for a single site
- Improve article-body quality on noisy pages
- Preserve inline article images when they belong to the main content
- Avoid regressing existing simple article pages
- Keep the implementation small enough for an MVP codebase

## Non-Goals

- No site-specific extractor plugins in this iteration
- No full browser replay or semantic understanding pipeline
- No LLM-based content extraction
- No replacement of the current archive file layout

## Current Problem

The current logic uses:

1. `trafilatura.extract(..., output_format="html", include_images=True)`
2. fallback to `readability-lxml`
3. if the extracted HTML has no `<img>` but the original HTML does, return the full original HTML

That third rule is too blunt. It restores the whole page instead of recovering the main content region. On pages with large amounts of chrome, legal copy, or app-shell markup, the resulting readable file becomes worse than either extractor candidate.

## Library Direction

Keep the existing baseline libraries:

- `trafilatura` remains useful for generic extraction and configurable output, including image-aware extraction in its Python API
- `readability-lxml` remains a viable alternate candidate for article-body extraction

I considered adding a new primary extraction dependency immediately, but current evidence does not justify it yet:

- the open benchmark maintained by Scrapinghub/Zyte still includes both `readability-lxml` and `trafilatura` among serious article-extraction baselines
- `newspaper4k` is active and attractive for article/news extraction, but it is news-oriented and would add another large heuristic layer before we have exhausted improvements to the current pipeline

Recommended direction:

- improve the generic pipeline around the current libraries first
- keep future extractor compatibility possible behind a candidate-selection interface

## Proposed Extraction Pipeline

### 1. Pre-clean the DOM

Before scoring or passing content downstream:

- remove `script`, `style`, `noscript`, `template`, `svg`, `canvas`, `iframe`
- remove obvious chrome containers such as `header`, `footer`, `nav`, `aside`, `form`
- remove elements whose class/id/role matches common noise patterns:
  - `footer`, `copyright`, `recommend`, `related`, `sidebar`, `toolbar`, `comment`, `login`, `modal`, `popup`, `banner`, `ad`
- remove blocks with very low text density and high link density

This should happen on a cloned soup so the original snapshot remains untouched.

### 2. Build Multiple Readable Candidates

Generate candidates from:

- `trafilatura`
- `readability-lxml`
- a new generic DOM-scoring candidate extracted from the cleaned soup

The DOM-scoring candidate should:

- inspect likely content containers such as `article`, `main`, `section`, `div`
- score them using:
  - total text length
  - paragraph count
  - image count
  - link density penalty
  - boilerplate keyword penalty
- choose the highest-quality block above a minimum threshold

### 3. Select the Best Candidate

Choose among candidates using a lightweight quality score:

- reward text length, paragraph count, and images
- penalize link density
- penalize repeated legal/ICP/footer phrases
- reject candidates that are too short or dominated by navigational text

Important change:

- do not fall back to the full original page solely because the chosen candidate lacks images
- instead prefer the best candidate that has acceptable body quality

### 4. Preserve Metadata Separately

Continue extracting title separately from:

- `<title>`
- first meaningful `<h1>`
- readable candidate title fallback

Metadata extraction should remain independent from body selection.

## Testing Strategy

Add regression tests for:

1. noisy page with footer/legal/recommendation clutter
   - expected: readable output keeps the main article body and drops obvious noise
2. page with article text plus inline images
   - expected: main article body survives and main images remain
3. WeChat-style or public-article-like fixture
   - expected: readable output contains the article body instead of whole-page chrome
4. existing simple article fixture
   - expected: no regression

## References

- Trafilatura Python usage docs: https://trafilatura.readthedocs.io/en/latest/usage-python.html
- Trafilatura core functions docs: https://trafilatura.readthedocs.io/en/stable/corefunctions.html
- readability-lxml repository: https://github.com/predatell/python-readability-lxml
- Article extraction benchmark: https://github.com/scrapinghub/article-extraction-benchmark
- Newspaper4k repository: https://github.com/AndyTheFactory/newspaper4k
