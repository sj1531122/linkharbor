# LinkHarbor Clean Reader Design

## Summary

Add a clean reading presentation for archived entries so WeChat articles render as a calm, site-native reading page instead of leaking large amounts of source-page inline styling and clutter.

## Problem

The archive pipeline now captures and extracts WeChat article bodies successfully, but the current detail page still renders the extracted HTML almost raw. That causes:

- heavy inline styles from the source page
- hidden or layout-oriented wrapper elements leaking into the reader
- secondary raw panels competing with the main reading experience

The result is readable, but visually noisy.

## Goals

- Keep `readable.html` as the main reading surface
- Strip source-page presentation attributes so the site can control typography and spacing
- Remove obviously hidden nodes from the reading surface
- Make the detail page prioritize the reading view and demote snapshot/markdown/metadata

## Non-Goals

- No changes to fetch behavior
- No WYSIWYG recreation of the original article
- No JavaScript tab system

## Approach

Recommended approach:

- strengthen the existing display sanitization in `web/routes.py`
- remove inline styles, classes, ids, and data attributes from readable output while preserving safe content attributes such as `href`, `src`, and `alt`
- remove nodes that are hidden via inline style
- redesign the detail template so the reading view is primary and raw views live in collapsed `<details>` sections
- add CSS specifically for long-form reading

## Success Criteria

- the entry detail page reads like a clean article page
- source-page visual clutter is substantially reduced
- snapshot/markdown/metadata remain available for inspection
- existing reader tests stay green and new sanitization/layout tests pass
