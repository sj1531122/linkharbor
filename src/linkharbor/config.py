from pathlib import Path

from pydantic import BaseModel
from pydantic_settings import BaseSettings, SettingsConfigDict


class WechatArticleCredentials(BaseModel):
    cookie: str
    user_agent: str | None = None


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
    worker_poll_interval_seconds: float = 5.0
