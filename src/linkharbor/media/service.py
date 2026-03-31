from dataclasses import dataclass
from pathlib import Path

from sqlalchemy.orm import Session

from linkharbor.config import Settings
from linkharbor.models import Asset, AssetReplica


def _find_archive_dir(archive_root: Path, entry_id: int) -> Path | None:
    matches = list(archive_root.glob(f"*/*/{entry_id}"))
    return matches[0] if matches else None


@dataclass(slots=True)
class ResolvedAsset:
    asset: Asset
    replica: AssetReplica | None
    file_path: Path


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

        replica = (
            session.query(AssetReplica)
            .filter(AssetReplica.asset_id == asset.id)
            .filter(AssetReplica.backend == "local")
            .filter(AssetReplica.status == "ready")
            .order_by(AssetReplica.id.desc())
            .first()
        )

        relative_path = replica.local_path if replica and replica.local_path else asset.local_path
        archive_dir = _find_archive_dir(self._settings.archive_root, entry_id)
        if archive_dir is None or not relative_path:
            return None

        root = archive_dir.resolve()
        target = (archive_dir / relative_path).resolve()
        if root not in target.parents and target != root:
            return None
        if not target.is_file():
            return None

        return ResolvedAsset(asset=asset, replica=replica, file_path=target)
