from pathlib import Path

from linkharbor.models import Asset, AssetReplica, Entry


def test_sync_pending_s3_replicas_uploads_local_assets(session, settings, monkeypatch):
    settings.media_s3_enabled = True
    settings.media_s3_bucket = "archive-assets"
    settings.media_s3_public_base_url = "https://cdn.example.com"

    entry = Entry(
        original_url="https://example.com/sync",
        normalized_url="https://example.com/sync",
        status="success",
    )
    session.add(entry)
    session.flush()

    archive_dir = settings.archive_root / "2026" / "03" / str(entry.id)
    assets_dir = archive_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    local_path = assets_dir / "cover.png"
    local_path.write_bytes(b"fake-image")

    asset = Asset(
        entry_id=entry.id,
        source_url="https://example.com/cover.png",
        local_path="assets/cover.png",
        asset_name="cover.png",
    )
    session.add(asset)
    session.flush()
    session.add(
        AssetReplica(
            asset_id=asset.id,
            backend="local",
            status="ready",
            local_path="assets/cover.png",
        )
    )
    session.commit()

    uploaded: dict[str, Path | str] = {}

    class FakeS3MediaBackend:
        def __init__(self, config):
            self._config = config

        def upload(self, *, local_path: Path, storage_key: str):
            uploaded["local_path"] = local_path
            uploaded["storage_key"] = storage_key
            from linkharbor.models import AssetReplica

            return AssetReplica(
                backend="s3",
                status="ready",
                storage_key=storage_key,
            )

    monkeypatch.setattr("linkharbor.media.sync.S3MediaBackend", FakeS3MediaBackend)

    from linkharbor.media.sync import sync_pending_s3_replicas

    synced = sync_pending_s3_replicas(session, settings)

    assert synced == 1
    assert uploaded["local_path"] == local_path
    assert uploaded["storage_key"] == f"entries/{entry.id}/assets/cover.png"

    s3_replica = (
        session.query(AssetReplica)
        .filter(AssetReplica.asset_id == asset.id)
        .filter(AssetReplica.backend == "s3")
        .one()
    )
    assert s3_replica.status == "ready"
    assert s3_replica.storage_key == f"entries/{entry.id}/assets/cover.png"
