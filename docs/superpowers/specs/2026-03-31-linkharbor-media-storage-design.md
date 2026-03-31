# LinkHarbor Media Storage Design

## Summary

Add a stable media layer for archived article assets so images are no longer tied to one storage location. The system should keep local disk as the primary immediate archive target, replicate assets to S3-compatible object storage for durable remote retention, and optionally mirror assets to a Telegram Channel as a free secondary backup.

## Problem

The current archive pipeline writes images only into per-entry local `assets/` directories and serves them directly from disk. That leaves several gaps:

- local-only media is fragile for long-term retention
- there is no stable storage abstraction for future backends
- old WeChat articles can contain deferred image sources and mixed delivery behavior
- there is no recovery path if a local asset disappears later

The product goal is long-term stable archiving, so media access must be controlled by LinkHarbor rather than by whichever upstream image host or temporary storage URL happens to exist.

## Goals

- expose a stable LinkHarbor-owned media URL for archived assets
- keep local disk writes as the first successful archive copy
- replicate assets to an S3-compatible backend, with Cloudflare R2 as the intended first provider
- support Telegram Channel as an optional free backup layer
- allow future asset repair when one replica is missing but another still exists

## Non-Goals

- No direct exposure of Telegram temporary download URLs to the frontend
- No replacement of the existing article archive directory structure
- No dependency on Telegram for normal page rendering success
- No attempt to turn the system into a general-purpose public image hosting product

## Approach

Recommended approach:

- introduce a media storage abstraction with three replica backends: `local`, `s3`, and `telegram`
- keep article extraction writing images to local archive storage synchronously
- record one logical asset plus per-backend replica state in the database
- serve frontend image requests through a LinkHarbor-controlled media route
- resolve reads in this order: local replica, then S3 replica, then Telegram-backed recovery
- upload remote replicas asynchronously after the local write succeeds
- treat Telegram as backup-only storage by saving recoverable identifiers such as `message_id`, `file_id`, and `file_unique_id`, not Telegram file URLs

## Data Model

- split the current single `assets` concept into two layers:
- `assets`: one logical asset per archived media object, including `entry_id`, `source_url`, `asset_name`, hash, mime type, and size
- `asset_replicas`: one record per backend copy, including backend name, status, storage key/path, verification timestamp, and backend-specific metadata
- continue writing archive `meta.json`, but use it as a portable summary rather than the system of record

## Read/Write Flow

- On capture, write the local asset first and mark the `local` replica as ready
- Queue asynchronous replication to S3 and Telegram
- Keep archive success independent from remote replica success; failed replicas remain retryable
- On read, return local media immediately when present
- If local media is missing, fall back to S3
- If both local and S3 are missing but Telegram is ready, recover the file through the backend service and rehydrate a durable copy

## Deployment

- keep the media route in the existing `app`
- keep replication and repair tasks in the existing worker at first
- configure S3-compatible storage through environment variables so R2 can be used without provider-specific code paths
- configure Telegram backup separately and allow it to be disabled without affecting normal media reads

## Rollout

- Phase 1: add the media abstraction, database support, and stable media route while preserving local-first behavior
- Phase 2: add S3-compatible replication and read fallback
- Phase 3: add Telegram Channel backup and repair-oriented recovery flows

## Success Criteria

- archived entries use a LinkHarbor-owned stable media path rather than depending on local-only relative files
- new assets are stored locally and replicated remotely without blocking archive completion
- the system can still render an entry if one replica backend becomes unavailable
- Telegram remains optional backup storage rather than a required serving dependency
- future repair jobs can restore missing local assets from S3 or Telegram metadata
