from pathlib import Path

from pydantic import BaseModel
from pydantic_settings import BaseSettings, SettingsConfigDict


class WechatArticleCredentials(BaseModel):
    cookie: str
    user_agent: str | None = None


class MediaS3Settings(BaseModel):
    enabled: bool = False
    endpoint: str | None = None
    bucket: str | None = None
    access_key_id: str | None = None
    secret_access_key: str | None = None
    public_base_url: str | None = None


class MediaTelegramSettings(BaseModel):
    enabled: bool = False
    bot_token: str | None = None
    chat_id: str | None = None


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="LINKHARBOR_",
        env_file=".env",
        extra="ignore",
    )

    data_dir: Path = Path("data")
    sqlite_path: Path = Path("data/linkharbor.db")
    archive_root: Path = Path("data/archive")
    wechat_token: str = "test-token"
    wechat_app_id: str | None = None
    wechat_encoding_aes_key: str | None = None
    wechat_article_credentials: WechatArticleCredentials | None = None
    allowed_sender_ids: list[str] = ["sender-123"]
    media_s3_enabled: bool = False
    media_s3_endpoint: str | None = None
    media_s3_bucket: str | None = None
    media_s3_access_key_id: str | None = None
    media_s3_secret_access_key: str | None = None
    media_s3_public_base_url: str | None = None
    media_telegram_enabled: bool = False
    media_telegram_bot_token: str | None = None
    media_telegram_chat_id: str | None = None
    worker_poll_interval_seconds: float = 5.0
    admin_username: str | None = None
    admin_password_hash: str | None = None
    admin_session_secret: str = "change-me-admin-session-secret"

    @property
    def media_s3(self) -> MediaS3Settings:
        return MediaS3Settings(
            enabled=self.media_s3_enabled,
            endpoint=self.media_s3_endpoint,
            bucket=self.media_s3_bucket,
            access_key_id=self.media_s3_access_key_id,
            secret_access_key=self.media_s3_secret_access_key,
            public_base_url=self.media_s3_public_base_url,
        )

    @property
    def media_telegram(self) -> MediaTelegramSettings:
        return MediaTelegramSettings(
            enabled=self.media_telegram_enabled,
            bot_token=self.media_telegram_bot_token,
            chat_id=self.media_telegram_chat_id,
        )
