from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from linkharbor.models import Asset, AssetReplica, Capture, Entry, MessageLink


def test_delete_entry_removes_related_rows_and_archive_dir(session: Session, settings):
    from linkharbor.admin.service import delete_entry

    entry = Entry(
        original_url="https://example.com/delete-me",
        normalized_url="https://example.com/delete-me",
        status="success",
    )
    session.add(entry)
    session.flush()

    capture = Capture(entry_id=entry.id, status="failed", error="boom")
    asset = Asset(
        entry_id=entry.id,
        source_url="https://example.com/cover.png",
        local_path="assets/cover.png",
    )
    session.add_all([capture, asset])
    session.flush()
    session.add(
        AssetReplica(
            asset_id=asset.id,
            backend="local",
            status="ready",
            local_path="assets/cover.png",
        )
    )
    session.add(MessageLink(entry_id=entry.id, url=entry.original_url))
    session.commit()

    archive_dir = settings.archive_root / "2026" / "03" / str(entry.id)
    archive_dir.mkdir(parents=True, exist_ok=True)
    (archive_dir / "meta.json").write_text("{}", encoding="utf-8")

    result = delete_entry(session, settings, entry.id)

    assert result.deleted is True
    assert result.archive_cleanup_failed is False
    assert result.error is None
    assert session.get(Entry, entry.id) is None
    assert session.query(Capture).filter(Capture.entry_id == entry.id).count() == 0
    assert session.query(Asset).filter(Asset.entry_id == entry.id).count() == 0
    assert session.query(MessageLink).filter(MessageLink.entry_id == entry.id).count() == 0
    assert session.query(AssetReplica).count() == 0
    assert not archive_dir.exists()


def test_delete_entry_reports_archive_cleanup_failure_after_db_delete(
    session: Session,
    settings,
    monkeypatch: pytest.MonkeyPatch,
):
    from linkharbor.admin.service import delete_entry

    entry = Entry(
        original_url="https://example.com/delete-partial",
        normalized_url="https://example.com/delete-partial",
        status="success",
    )
    session.add(entry)
    session.commit()

    archive_dir = settings.archive_root / "2026" / "03" / str(entry.id)
    archive_dir.mkdir(parents=True, exist_ok=True)

    def _boom(_: Path) -> None:
        raise OSError("cannot remove archive")

    monkeypatch.setattr("linkharbor.admin.service.shutil.rmtree", _boom)

    result = delete_entry(session, settings, entry.id)

    assert result.deleted is True
    assert result.archive_cleanup_failed is True
    assert "cannot remove archive" in str(result.error)
    assert session.get(Entry, entry.id) is None
    assert archive_dir.exists()
