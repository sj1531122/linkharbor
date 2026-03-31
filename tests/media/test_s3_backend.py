from pathlib import Path


def test_s3_backend_uploads_local_asset(tmp_path, monkeypatch):
    from linkharbor.config import MediaS3Settings
    from linkharbor.media.s3_backend import S3MediaBackend

    uploaded: dict[str, object] = {}

    class FakeS3Client:
        def upload_fileobj(self, fileobj, bucket, key, ExtraArgs=None):
            uploaded["bucket"] = bucket
            uploaded["key"] = key
            uploaded["body"] = fileobj.read()
            uploaded["extra_args"] = ExtraArgs

    monkeypatch.setattr(
        "linkharbor.media.s3_backend.boto3.client",
        lambda *args, **kwargs: FakeS3Client(),
    )

    local_path = tmp_path / "cover.png"
    local_path.write_bytes(b"fake-image")

    backend = S3MediaBackend(
        MediaS3Settings(
            enabled=True,
            endpoint="https://example.r2.cloudflarestorage.com",
            bucket="archive-assets",
            access_key_id="key",
            secret_access_key="secret",
            public_base_url="https://cdn.example.com",
        )
    )

    replica = backend.upload(local_path=local_path, storage_key="entries/1/assets/cover.png")

    assert replica.backend == "s3"
    assert replica.storage_key == "entries/1/assets/cover.png"
    assert uploaded["bucket"] == "archive-assets"
    assert uploaded["key"] == "entries/1/assets/cover.png"
    assert uploaded["body"] == b"fake-image"

