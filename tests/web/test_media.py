from linkharbor.models import Asset, AssetReplica, Entry


def test_media_route_serves_local_replica(test_client, session, settings):
    entry = Entry(
        original_url="https://example.com/media",
        normalized_url="https://example.com/media",
        status="success",
    )
    session.add(entry)
    session.flush()

    archive_dir = settings.archive_root / "2026" / "03" / str(entry.id)
    assets_dir = archive_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    (assets_dir / "cover.png").write_bytes(b"fake-image")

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

    response = test_client.get(f"/media/{entry.id}/cover.png")

    assert response.status_code == 200
    assert response.content == b"fake-image"


def test_media_route_redirects_to_s3_replica_when_local_missing(test_client, session, settings):
    settings.media_s3_public_base_url = "https://cdn.example.com"

    entry = Entry(
        original_url="https://example.com/media-remote",
        normalized_url="https://example.com/media-remote",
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
            storage_key=f"entries/{entry.id}/assets/cover.png",
        )
    )
    session.commit()

    response = test_client.get(f"/media/{entry.id}/cover.png", follow_redirects=False)

    assert response.status_code == 307
    assert response.headers["location"] == f"https://cdn.example.com/entries/{entry.id}/assets/cover.png"
