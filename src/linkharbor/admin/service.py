import logging
import shutil
from dataclasses import dataclass

from sqlalchemy.orm import Session

from linkharbor.archive.storage import find_archive_dir
from linkharbor.config import Settings
from linkharbor.models import Asset, AssetReplica, Capture, Entry, MessageLink


logger = logging.getLogger(__name__)


@dataclass(slots=True)
class DeleteEntryResult:
    entry_id: int
    deleted: bool
    archive_cleanup_failed: bool = False
    error: str | None = None


def delete_entry(session: Session, settings: Settings, entry_id: int) -> DeleteEntryResult:
    entry = session.get(Entry, entry_id)
    if entry is None:
        return DeleteEntryResult(entry_id=entry_id, deleted=False, error="entry not found")

    archive_dir = find_archive_dir(settings.archive_root, entry_id)

    try:
        asset_ids = [
            asset_id
            for (asset_id,) in session.query(Asset.id).filter(Asset.entry_id == entry_id).all()
        ]
        if asset_ids:
            session.query(AssetReplica).filter(
                AssetReplica.asset_id.in_(asset_ids)
            ).delete(synchronize_session=False)
        session.query(Asset).filter(Asset.entry_id == entry_id).delete(synchronize_session=False)
        session.query(Capture).filter(Capture.entry_id == entry_id).delete(synchronize_session=False)
        session.query(MessageLink).filter(MessageLink.entry_id == entry_id).delete(
            synchronize_session=False
        )
        session.delete(entry)
        session.commit()
    except Exception as exc:
        session.rollback()
        return DeleteEntryResult(entry_id=entry_id, deleted=False, error=str(exc))

    if archive_dir is None:
        return DeleteEntryResult(entry_id=entry_id, deleted=True)

    try:
        shutil.rmtree(archive_dir)
    except OSError as exc:
        logger.warning("failed to remove archive directory for entry %s: %s", entry_id, exc)
        return DeleteEntryResult(
            entry_id=entry_id,
            deleted=True,
            archive_cleanup_failed=True,
            error=str(exc),
        )

    return DeleteEntryResult(entry_id=entry_id, deleted=True)


def delete_entries(session: Session, settings: Settings, entry_ids: list[int]) -> list[DeleteEntryResult]:
    return [delete_entry(session, settings, entry_id) for entry_id in entry_ids]
