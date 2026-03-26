from datetime import datetime, UTC
from pathlib import Path

from sqlalchemy.orm import Session

from linkharbor.archive.extractor import extract_archive
from linkharbor.archive.fetcher import fetch_and_snapshot
from linkharbor.archive.storage import ensure_archive_dir
from linkharbor.models import Capture, Entry


def run_next_capture(session: Session, archive_root: Path) -> Capture | None:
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
        result = fetch_and_snapshot(entry.original_url, archive_dir)
    except Exception as exc:  # pragma: no cover - defensive path
        capture.status = "failed"
        capture.error = str(exc)
        entry.status = "failed"
        session.commit()
        return capture

    if result.content_path.exists() and result.content_path.suffix == ".html":
        html = result.content_path.read_text(encoding="utf-8")
        extract_archive(html=html, base_url=entry.original_url, archive_dir=archive_dir)

    capture.status = result.status
    capture.error = None
    entry.status = result.status
    session.commit()
    return capture
