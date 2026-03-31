from dataclasses import dataclass
from pathlib import Path

from sqlalchemy.orm import Session

from linkharbor.config import Settings
from linkharbor.media.s3_backend import S3MediaBackend
from linkharbor.models import Asset, AssetReplica


def _find_archive_dir(archive_root: Path, entry_id: int) -> Path | None:
    matches = list(archive_root.glob(f"*/*/{entry_id}"))
    return matches[0] if matches else None


@dataclass(slots=True)
class ResolvedAsset:
    asset: Asset
    replica: AssetReplica | None
    file_path: Path | None = None
    redirect_url: str | None = None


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


class MediaService:
    def __init__(self, settings: Settings):
        self._settings = settings

    def resolve_asset(self, session: Session, entry_id: int, asset_name: str) -> ResolvedAsset | None:
        assets = session.query(Asset).filter(Asset.entry_id == entry_id).all()
        asset = next(
            (
                candidate
                for candidate in assets
                if candidate.asset_name == asset_name or Path(candidate.local_path).name == asset_name
            ),
            None,
        )
        if asset is None:
            return None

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
            self._settings.archive_root,
            entry_id=entry_id,
            relative_path=relative_path,
        )
        if local_path is not None:
            return ResolvedAsset(asset=asset, replica=local_replica, file_path=local_path)

        s3_replica = (
            session.query(AssetReplica)
            .filter(AssetReplica.asset_id == asset.id)
            .filter(AssetReplica.backend == "s3")
            .filter(AssetReplica.status == "ready")
            .order_by(AssetReplica.id.desc())
            .first()
        )
        if s3_replica is None or not s3_replica.storage_key:
            return None

        redirect_url = S3MediaBackend(self._settings.media_s3).resolve_url(s3_replica.storage_key)
        return ResolvedAsset(asset=asset, replica=s3_replica, redirect_url=redirect_url)
