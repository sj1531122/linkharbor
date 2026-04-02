# LinkHarbor Admin Content Management Design

## Summary

Add a minimal authenticated admin interface for managing archived homepage content.
The first version will focus on permanent deletion of invalid entries, basic list browsing,
and narrowing homepage visibility to `success` and `partial_success` entries.

## Goals

- Provide a simple admin login protected by a fixed username and password.
- Add an `/admin` area for browsing archived entries.
- Allow permanent deletion of a single entry or multiple selected entries.
- Remove deleted entries from both the database and local archive storage.
- Keep the homepage focused on usable content by excluding `failed` entries.

## Non-Goals

- Multi-user administration or role management.
- Public internet access for the admin area.
- Entry editing, tagging, sorting, pinning, or recovery workflows.
- Trash or soft-delete behavior.
- API-first or separate frontend architecture.
- Audit logs in the first version.

## Current State

The current app uses server-rendered FastAPI routes and Jinja templates for the public UI.
Homepage rendering is implemented in `src/linkharbor/web/routes.py`, while entry data is
stored in a small SQLite schema containing `Entry`, `Capture`, `Asset`, `AssetReplica`,
and `MessageLink`.

The homepage currently reads all entries and builds cards from archive metadata. There is
no authenticated management surface and no supported delete workflow for invalid content.

## User Decisions

The design reflects these approved constraints:

- Delete means permanent deletion.
- Admin access uses a fixed username and password.
- Version one includes list view plus single and bulk delete.
- Admin list defaults to all entries, with an additional "homepage visible" view.
- Homepage should only show `success` and `partial_success`.
- Admin access is initially local or intranet only.

## Proposed Architecture

Add a dedicated admin module alongside the existing public web module:

- `src/linkharbor/admin/routes.py`
- `src/linkharbor/admin/auth.py`
- `src/linkharbor/admin/service.py`
- `src/linkharbor/templates/admin_login.html`
- `src/linkharbor/templates/admin_entries.html`

Integrate the admin router into `create_app()` in `src/linkharbor/main.py`.

The admin area will remain server-rendered and reuse the current FastAPI + Jinja stack.
This keeps the implementation aligned with the rest of the project and avoids introducing
an unnecessary frontend application.

## Configuration

Add the following settings to `src/linkharbor/config.py` and `.env.example`:

- `LINKHARBOR_ADMIN_USERNAME`
- `LINKHARBOR_ADMIN_PASSWORD_HASH`
- `LINKHARBOR_ADMIN_SESSION_SECRET`

The stored password value should be a hash, not plaintext. The login form will accept a
plaintext password and verify it against the configured hash. The session secret will be
used to protect signed session cookies.

## Authentication Model

The admin area will use cookie-based sessions.

### Routes

- `GET /admin/login`
- `POST /admin/login`
- `POST /admin/logout`
- `GET /admin/entries`
- `POST /admin/entries/delete`
- `POST /admin/entries/{entry_id}/delete`

### Behavior

- Unauthenticated requests to `/admin/*` redirect to `/admin/login`.
- Successful login creates a signed session cookie.
- Failed login redisplays the form with a generic error.
- Logout clears the session and redirects to `/admin/login`.

Version one assumes the admin area is only exposed on trusted local or intranet surfaces.
It is still protected by login, but no additional network hardening is part of this change.

## Admin Entries View

The main admin page is `GET /admin/entries`.

### Filters

Support a simple view switch:

- `scope=all`
- `scope=homepage`

Definitions:

- `all`: all `Entry` rows
- `homepage`: entries whose `status` is `success` or `partial_success`

Version one does not add extra search or status filters because the approved scope is
minimal management only.

### Display Fields

Each row should show:

- checkbox
- entry id
- derived title
- original URL
- source host
- status
- created timestamp
- actions: `View`, `Delete`

Title derivation should reuse existing homepage logic:

1. `meta.json.title` when available
2. extracted readable heading when available
3. fallback to `entry.original_url`

The `View` action links to the existing `/entries/{id}` page rather than creating a
separate admin detail page.

## Homepage Rule Change

Update the public homepage query in `src/linkharbor/web/routes.py` so `/` only includes:

- `success`
- `partial_success`

`failed` entries will remain accessible through the existing failed page, but they should
not appear in the editorial homepage layout.

This reduces manual cleanup pressure and aligns the public homepage with the new admin
"homepage visible" filter.

## Delete Semantics

Deletion is permanent and immediate after confirmation.

### Single Delete

`POST /admin/entries/{entry_id}/delete`

- Requires an authenticated admin session.
- Performs a permanent delete for the target entry.
- Redirects back to the admin list with a flash-style result message.

### Bulk Delete

`POST /admin/entries/delete`

- Requires an authenticated admin session.
- Accepts multiple selected `entry_id` values.
- Permanently deletes all selected entries.
- Redirects back to the admin list with a result summary.

## Deletion Service Behavior

Implement deletion in a dedicated service rather than inline route logic.

For each target entry:

1. Load the `Entry`.
2. Collect `Asset.id` values for the entry.
3. Delete `AssetReplica` rows for those assets.
4. Delete `Asset` rows for the entry.
5. Delete `Capture` rows for the entry.
6. Delete `MessageLink` rows whose `entry_id` matches.
7. Delete the `Entry`.
8. Commit the database transaction.
9. Remove the matching archive directory from local storage.

The archive directory currently lives under:

- `data/archive/YYYY/MM/<entry_id>`

The implementation should locate the real directory using the same lookup pattern the
reader already uses, rather than reconstructing a date path from assumptions.

## Failure Handling

### Database failure

- Abort the delete operation for that entry.
- Do not remove local files.
- Return a failure message for the affected entry.

### Archive file deletion failure

- Keep the database delete committed.
- Log the filesystem cleanup failure.
- Return a partial-success message indicating the entry was removed from the app but local
  archive files could not be fully deleted.

This tradeoff keeps the visible content state correct even if local cleanup has to be
handled manually afterward.

## UI Behavior

The admin UI should be more compact and operational than the public homepage, while still
reusing the same visual family.

### Admin login page

- simple centered card
- username input
- password input
- sign-in button
- inline error state

### Admin entries page

- scope tabs or segmented controls for `All` and `Homepage Visible`
- table-like list or dense stacked cards
- select-all checkbox
- single-row delete button
- bulk delete submit button
- confirmation before destructive actions

Use native confirmation dialogs in version one for both single and bulk delete actions.

## Security Notes

- Admin credentials must come from environment-backed settings.
- The password should be stored as a hash.
- Session cookies should be `HttpOnly`.
- Use `SameSite=Lax` by default.
- Mark cookies `Secure` when running behind HTTPS in future deployment updates.
- Do not expose admin links from the public homepage navigation.

## Testing Strategy

Add tests covering:

### Authentication

- login succeeds with correct username and password
- login fails with incorrect credentials
- unauthenticated access to `/admin/entries` redirects to `/admin/login`
- logout clears the session

### Homepage behavior

- homepage excludes `failed` entries
- homepage still includes `success` and `partial_success`

### Admin list behavior

- `scope=all` returns all entries
- `scope=homepage` returns only homepage-visible entries
- admin entries page shows delete controls

### Delete behavior

- single delete removes `Entry`, `Capture`, `Asset`, `AssetReplica`, and `MessageLink`
- single delete removes the archive directory from disk
- bulk delete removes multiple selected entries
- delete failure handling preserves expected semantics for database or filesystem errors

## Implementation Notes

- Prefer reusing existing helper logic for locating archive directories and deriving display
  metadata instead of duplicating reader logic.
- Keep admin-specific delete behavior out of `web/routes.py`.
- Use a small internal service boundary so future actions such as retry or hide can be
  added without rewriting admin routes.

## Rollout Plan

Phase 1:

- add config
- add session/auth support
- add admin templates and routes
- add delete service
- restrict homepage to visible statuses
- add tests

Phase 2, if needed later:

- search and filter controls
- retry actions from admin
- audit trail
- public deployment hardening for remote admin access
