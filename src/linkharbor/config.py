from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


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
    allowed_sender_ids: list[str] = ["sender-123"]
    worker_poll_interval_seconds: float = 5.0
