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
