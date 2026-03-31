from linkharbor.media.service import MediaService
from linkharbor.models import Asset, AssetReplica, Entry


def test_media_service_falls_back_to_s3_replica_when_local_file_missing(session, settings):
    settings.media_s3_public_base_url = "https://cdn.example.com"

    entry = Entry(
        original_url="https://example.com/media-fallback",
        normalized_url="https://example.com/media-fallback",
        status="success",
    )
    session.add(entry)
    session.flush()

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
            storage_key="entries/1/assets/cover.png",
        )
    )
    session.commit()

    resolved = MediaService(settings).resolve_asset(session, entry.id, "cover.png")

    assert resolved is not None
    assert resolved.redirect_url == "https://cdn.example.com/entries/1/assets/cover.png"


def test_media_service_restores_local_asset_from_telegram_replica(session, settings, monkeypatch):
    settings.media_telegram_enabled = True
    settings.media_telegram_bot_token = "token"
    settings.media_telegram_chat_id = "-100123"

    entry = Entry(
        original_url="https://example.com/telegram-repair",
        normalized_url="https://example.com/telegram-repair",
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
            backend="telegram",
            status="ready",
            telegram_message_id="42",
            telegram_file_id="file-id",
            telegram_file_unique_id="unique-id",
        )
    )
    session.commit()

    class FakeTelegramMediaBackend:
        def __init__(self, bot_token, chat_id=None):
            self._bot_token = bot_token
            self._chat_id = chat_id

        def download(self, *, file_id: str) -> bytes:
            assert file_id == "file-id"
            return b"restored-image"

    monkeypatch.setattr("linkharbor.media.service.TelegramMediaBackend", FakeTelegramMediaBackend)

    resolved = MediaService(settings).resolve_asset(session, entry.id, "cover.png")

    assert resolved is not None
    assert resolved.redirect_url is None
    assert resolved.file_path is not None
    assert resolved.file_path.read_bytes() == b"restored-image"

    local_replica = (
        session.query(AssetReplica)
        .filter(AssetReplica.asset_id == asset.id)
        .filter(AssetReplica.backend == "local")
        .filter(AssetReplica.status == "ready")
        .one()
    )
    assert local_replica.local_path == "assets/cover.png"
