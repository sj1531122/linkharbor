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


def test_sync_pending_telegram_replicas_uploads_local_assets(session, settings, monkeypatch):
    settings.media_telegram_enabled = True
    settings.media_telegram_bot_token = "token"
    settings.media_telegram_chat_id = "-100123"

    entry = Entry(
        original_url="https://example.com/telegram-sync",
        normalized_url="https://example.com/telegram-sync",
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

    class FakeTelegramMediaBackend:
        def __init__(self, bot_token, chat_id):
            self._bot_token = bot_token
            self._chat_id = chat_id

        def upload(self, *, local_path: Path, caption: str | None = None):
            uploaded["local_path"] = local_path
            uploaded["caption"] = caption or ""
            from linkharbor.models import AssetReplica

            return AssetReplica(
                backend="telegram",
                status="ready",
                telegram_message_id="42",
                telegram_file_id="file-id",
                telegram_file_unique_id="unique-id",
            )

    monkeypatch.setattr("linkharbor.media.sync.TelegramMediaBackend", FakeTelegramMediaBackend)

    from linkharbor.media.sync import sync_pending_telegram_replicas

    synced = sync_pending_telegram_replicas(session, settings)

    assert synced == 1
    assert uploaded["local_path"] == local_path
    assert uploaded["caption"] == f"entries/{entry.id}/assets/cover.png"

    telegram_replica = (
        session.query(AssetReplica)
        .filter(AssetReplica.asset_id == asset.id)
        .filter(AssetReplica.backend == "telegram")
        .one()
    )
    assert telegram_replica.status == "ready"
    assert telegram_replica.telegram_file_id == "file-id"


def test_sync_pending_media_replicas_repairs_missing_local_asset_from_s3(
    session, settings, monkeypatch
):
    settings.media_s3_enabled = True
    settings.media_s3_bucket = "archive-assets"
    settings.media_s3_public_base_url = "https://cdn.example.com"

    entry = Entry(
        original_url="https://example.com/media-repair",
        normalized_url="https://example.com/media-repair",
        status="success",
    )
    session.add(entry)
    session.flush()

    archive_dir = settings.archive_root / "2026" / "03" / str(entry.id)
    archive_dir.mkdir(parents=True, exist_ok=True)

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
            backend="s3",
            status="ready",
            storage_key=f"entries/{entry.id}/assets/cover.png",
        )
    )
    session.commit()

    class FakeS3MediaBackend:
        def __init__(self, config):
            self._config = config

        def download(self, *, storage_key: str) -> bytes:
            assert storage_key == f"entries/{entry.id}/assets/cover.png"
            return b"restored-from-s3"

    monkeypatch.setattr("linkharbor.media.sync.S3MediaBackend", FakeS3MediaBackend)

    from linkharbor.media.sync import sync_pending_media_replicas

    synced = sync_pending_media_replicas(session, settings)

    restored_path = archive_dir / "assets" / "cover.png"
    assert synced == 1
    assert restored_path.read_bytes() == b"restored-from-s3"

    local_replica = (
        session.query(AssetReplica)
        .filter(AssetReplica.asset_id == asset.id)
        .filter(AssetReplica.backend == "local")
        .one()
    )
    assert local_replica.status == "ready"
    assert local_replica.local_path == "assets/cover.png"
