from pathlib import Path

from sqlalchemy.orm import Session

from linkharbor.config import Settings
from linkharbor.media.s3_backend import S3MediaBackend
from linkharbor.media.telegram_backend import TelegramMediaBackend
from linkharbor.models import Asset, AssetReplica


def _find_archive_dir(archive_root: Path, entry_id: int) -> Path | None:
    matches = list(archive_root.glob(f"*/*/{entry_id}"))
    return matches[0] if matches else None


def _resolve_local_asset_path(
    archive_root: Path,
    *,
    entry_id: int,
    relative_path: str | None,
) -> Path | None:
    if not relative_path:
        return None

    archive_dir = _find_archive_dir(archive_root, entry_id)
    if archive_dir is None:
        return None

    root = archive_dir.resolve()
    target = (archive_dir / relative_path).resolve()
    if root not in target.parents and target != root:
        return None
    if not target.is_file():
        return None
    return target


def _storage_key_for_asset(asset: Asset, relative_path: str) -> str:
    return f"entries/{asset.entry_id}/{relative_path.lstrip('./')}"


def sync_pending_s3_replicas(
    session: Session,
    settings: Settings,
    *,
    limit: int = 10,
) -> int:
    if not settings.media_s3.enabled:
        return 0

    backend = S3MediaBackend(settings.media_s3)
    synced = 0

    assets = session.query(Asset).order_by(Asset.id.asc()).all()
    for asset in assets:
        if synced >= limit:
            break

        ready_s3 = (
            session.query(AssetReplica)
            .filter(AssetReplica.asset_id == asset.id)
            .filter(AssetReplica.backend == "s3")
            .filter(AssetReplica.status == "ready")
            .order_by(AssetReplica.id.desc())
            .first()
        )
        if ready_s3 is not None:
            continue

        local_replica = (
            session.query(AssetReplica)
            .filter(AssetReplica.asset_id == asset.id)
            .filter(AssetReplica.backend == "local")
            .filter(AssetReplica.status == "ready")
            .order_by(AssetReplica.id.desc())
            .first()
        )

        relative_path = local_replica.local_path if local_replica and local_replica.local_path else asset.local_path
        local_path = _resolve_local_asset_path(
            settings.archive_root,
            entry_id=asset.entry_id,
            relative_path=relative_path,
        )
        if local_path is None or not relative_path:
            continue

        storage_key = _storage_key_for_asset(asset, relative_path)
        replica = (
            session.query(AssetReplica)
            .filter(AssetReplica.asset_id == asset.id)
            .filter(AssetReplica.backend == "s3")
            .order_by(AssetReplica.id.desc())
            .first()
        )
        if replica is None:
            replica = AssetReplica(asset_id=asset.id, backend="s3", status="pending")
            session.add(replica)
            session.flush()

        try:
            uploaded = backend.upload(
                local_path=local_path,
                storage_key=storage_key,
            )
            replica.status = uploaded.status
            replica.storage_key = uploaded.storage_key
            replica.etag = uploaded.etag
            replica.error = None
            synced += 1
        except Exception as exc:  # pragma: no cover - defensive path
            replica.status = "failed"
            replica.error = str(exc)

        session.commit()

    return synced


def sync_pending_telegram_replicas(
    session: Session,
    settings: Settings,
    *,
    limit: int = 10,
) -> int:
    if not settings.media_telegram.enabled:
        return 0
    if not settings.media_telegram.bot_token or not settings.media_telegram.chat_id:
        return 0

    backend = TelegramMediaBackend(
        settings.media_telegram.bot_token,
        settings.media_telegram.chat_id,
    )
    synced = 0

    assets = session.query(Asset).order_by(Asset.id.asc()).all()
    for asset in assets:
        if synced >= limit:
            break

        ready_telegram = (
            session.query(AssetReplica)
            .filter(AssetReplica.asset_id == asset.id)
            .filter(AssetReplica.backend == "telegram")
            .filter(AssetReplica.status == "ready")
            .order_by(AssetReplica.id.desc())
            .first()
        )
        if ready_telegram is not None:
            continue

        local_replica = (
            session.query(AssetReplica)
            .filter(AssetReplica.asset_id == asset.id)
            .filter(AssetReplica.backend == "local")
            .filter(AssetReplica.status == "ready")
            .order_by(AssetReplica.id.desc())
            .first()
        )

        relative_path = local_replica.local_path if local_replica and local_replica.local_path else asset.local_path
        local_path = _resolve_local_asset_path(
            settings.archive_root,
            entry_id=asset.entry_id,
            relative_path=relative_path,
        )
        if local_path is None or not relative_path:
            continue

        caption = _storage_key_for_asset(asset, relative_path)
        replica = (
            session.query(AssetReplica)
            .filter(AssetReplica.asset_id == asset.id)
            .filter(AssetReplica.backend == "telegram")
            .order_by(AssetReplica.id.desc())
            .first()
        )
        if replica is None:
            replica = AssetReplica(asset_id=asset.id, backend="telegram", status="pending")
            session.add(replica)
            session.flush()

        try:
            uploaded = backend.upload(local_path=local_path, caption=caption)
            replica.status = uploaded.status
            replica.telegram_message_id = uploaded.telegram_message_id
            replica.telegram_file_id = uploaded.telegram_file_id
            replica.telegram_file_unique_id = uploaded.telegram_file_unique_id
            replica.error = None
            synced += 1
        except Exception as exc:  # pragma: no cover - defensive path
            replica.status = "failed"
            replica.error = str(exc)

        session.commit()

    return synced
