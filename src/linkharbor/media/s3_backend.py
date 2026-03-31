import io
import mimetypes
from pathlib import Path

import boto3

from linkharbor.config import MediaS3Settings
from linkharbor.models import AssetReplica


class S3MediaBackend:
    def __init__(self, settings: MediaS3Settings):
        self._settings = settings
        self._client = boto3.client(
            "s3",
            endpoint_url=settings.endpoint,
            aws_access_key_id=settings.access_key_id,
            aws_secret_access_key=settings.secret_access_key,
        )

    def upload(
        self,
        *,
        local_path: Path,
        storage_key: str,
        mime_type: str | None = None,
    ) -> AssetReplica:
        if not self._settings.bucket:
            raise ValueError("media_s3 bucket is required")

        extra_args: dict[str, str] = {}
        content_type = mime_type or mimetypes.guess_type(local_path.name)[0]
        if content_type:
            extra_args["ContentType"] = content_type

        with local_path.open("rb") as fileobj:
            self._client.upload_fileobj(
                fileobj,
                self._settings.bucket,
                storage_key,
                ExtraArgs=extra_args or None,
            )

        return AssetReplica(
            backend="s3",
            status="ready",
            storage_key=storage_key,
        )

    def public_url(self, storage_key: str) -> str | None:
        base_url = (self._settings.public_base_url or "").strip()
        if not base_url:
            return None
        return f"{base_url.rstrip('/')}/{storage_key.lstrip('/')}"

    def signed_url(self, storage_key: str, *, expires_in: int = 3600) -> str:
        if not self._settings.bucket:
            raise ValueError("media_s3 bucket is required")

        return self._client.generate_presigned_url(
            "get_object",
            Params={"Bucket": self._settings.bucket, "Key": storage_key},
            ExpiresIn=expires_in,
        )

    def download(self, *, storage_key: str) -> bytes:
        if not self._settings.bucket:
            raise ValueError("media_s3 bucket is required")

        buffer = io.BytesIO()
        self._client.download_fileobj(self._settings.bucket, storage_key, buffer)
        return buffer.getvalue()

    def resolve_url(self, storage_key: str) -> str:
        return self.public_url(storage_key) or self.signed_url(storage_key)
