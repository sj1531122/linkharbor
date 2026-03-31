import json
from datetime import datetime, UTC
from pathlib import Path

from sqlalchemy.orm import Session

from linkharbor.archive.extractor import extract_archive
from linkharbor.archive.fetcher import fetch_and_snapshot
from linkharbor.archive.storage import ensure_archive_dir, write_json
from linkharbor.config import Settings
from linkharbor.models import Asset, AssetReplica, Capture, Entry


def _mark_capture_degraded(
    session: Session,
    *,
    capture: Capture,
    entry: Entry,
    result_status: str,
    error: Exception,
    meta_path: Path,
) -> Capture:
    capture.status = "partial_success" if result_status == "success" else result_status
    capture.error = str(error)
    entry.status = capture.status

    if meta_path.exists():
        metadata = json.loads(meta_path.read_text(encoding="utf-8"))
        metadata["extraction_error"] = str(error)
        write_json(meta_path, metadata)

    session.commit()
    return capture


def run_next_capture(session: Session, archive_root: Path, settings: Settings) -> Capture | None:
    capture = (
        session.query(Capture)
        .filter(Capture.status == "pending")
        .order_by(Capture.id.asc())
        .first()
    )
    if capture is None:
        return None

    entry = session.get(Entry, capture.entry_id)
    if entry is None:
        capture.status = "failed"
        capture.error = "entry not found"
        session.commit()
        return capture

    capture.status = "running"
    capture.attempt_count += 1
    capture.started_at = datetime.now(UTC)
    session.flush()

    archive_dir = ensure_archive_dir(
        archive_root / capture.started_at.strftime("%Y") / capture.started_at.strftime("%m") / str(entry.id)
    )

    try:
        result = fetch_and_snapshot(entry.original_url, archive_dir, settings)
    except Exception as exc:  # pragma: no cover - defensive path
        capture.status = "failed"
        capture.error = str(exc)
        entry.status = "failed"
        session.commit()
        return capture

    if result.content_path.exists() and result.content_path.suffix == ".html":
        html = result.content_path.read_text(encoding="utf-8")
        try:
            extraction = extract_archive(
                html=html,
                base_url=entry.original_url,
                archive_dir=archive_dir,
                capture_status=result.status,
                capture_time=capture.started_at.isoformat() if capture.started_at else None,
                snapshot_path=result.content_path.name,
                original_url=entry.original_url,
            )

            existing_asset_ids = [
                asset_id for (asset_id,) in session.query(Asset.id).filter(Asset.entry_id == entry.id).all()
            ]
            if existing_asset_ids:
                session.query(AssetReplica).filter(
                    AssetReplica.asset_id.in_(existing_asset_ids)
                ).delete(synchronize_session=False)
            session.query(Asset).filter(Asset.entry_id == entry.id).delete()
            for asset in extraction.assets:
                asset_record = Asset(
                    entry_id=entry.id,
                    source_url=asset.source_url,
                    local_path=asset.local_path,
                    asset_name=asset.asset_name,
                    sha256=asset.sha256,
                    mime_type=asset.mime_type,
                    size_bytes=asset.size_bytes,
                )
                session.add(asset_record)
                session.flush()
                session.add(
                    AssetReplica(
                        asset_id=asset_record.id,
                        backend="local",
                        status="ready",
                        storage_key=asset.local_path,
                        local_path=asset.local_path,
                    )
                )

            metadata = json.loads(result.meta_path.read_text(encoding="utf-8"))
            metadata.update(
                {
                    "original_url": entry.original_url,
                    "capture_time": capture.started_at.isoformat() if capture.started_at else None,
                    "readable_path": extraction.readable_path.name,
                    "markdown_path": extraction.markdown_path.name,
                    "localized_assets": [asset.local_path for asset in extraction.assets],
                    "media": [
                        {
                            "asset_name": asset.asset_name,
                            "local_path": asset.local_path,
                            "sha256": asset.sha256,
                            "mime_type": asset.mime_type,
                            "size_bytes": asset.size_bytes,
                            "replicas": {"local": asset.local_path},
                        }
                        for asset in extraction.assets
                    ],
                }
            )
            if extraction.title:
                metadata["title"] = extraction.title
            write_json(result.meta_path, metadata)
        except Exception as exc:  # pragma: no cover - defensive path
            return _mark_capture_degraded(
                session,
                capture=capture,
                entry=entry,
                result_status=result.status,
                error=exc,
                meta_path=result.meta_path,
            )

    capture.status = result.status
    capture.error = None
    entry.status = result.status
    session.commit()
    return capture
