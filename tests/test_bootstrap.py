from pathlib import Path

from sqlalchemy import inspect

from linkharbor.config import Settings
from linkharbor.db import bootstrap_storage, get_engine


def test_bootstrap_storage_creates_db_archive_and_tables(tmp_path: Path):
    settings = Settings(
        data_dir=tmp_path,
        sqlite_path=tmp_path / "linkharbor.db",
        archive_root=tmp_path / "archive",
    )

    bootstrap_storage(settings)

    assert settings.sqlite_path.exists()
    assert settings.archive_root.is_dir()

    engine = get_engine(settings)
    table_names = set(inspect(engine).get_table_names())
    assert {"message_receipts", "entries", "captures", "assets", "asset_replicas", "message_links"} <= table_names


def test_bootstrap_storage_creates_media_replica_table(tmp_path: Path):
    settings = Settings(
        data_dir=tmp_path,
        sqlite_path=tmp_path / "linkharbor.db",
        archive_root=tmp_path / "archive",
    )

    bootstrap_storage(settings)

    engine = get_engine(settings)
    table_names = set(inspect(engine).get_table_names())
    assert "asset_replicas" in table_names


def test_bootstrap_storage_falls_back_to_project_local_data_when_docker_paths_are_unwritable(
    tmp_path: Path, monkeypatch
):
    monkeypatch.chdir(tmp_path)
    settings = Settings(
        data_dir=Path("/data"),
        sqlite_path=Path("/data/linkharbor.db"),
        archive_root=Path("/data/archive"),
    )

    bootstrap_storage(settings)

    assert settings.data_dir == Path("data")
    assert settings.sqlite_path == Path("data/linkharbor.db")
    assert settings.archive_root == Path("data/archive")
    assert (tmp_path / "data" / "linkharbor.db").exists()
    assert (tmp_path / "data" / "archive").is_dir()


def test_settings_ignore_non_app_env_keys(tmp_path: Path):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(
            [
                "LINKHARBOR_WECHAT_TOKEN=token-from-env",
                "LINKHARBOR_ALLOWED_SENDER_IDS=[\"sender-123\"]",
                "LINKHARBOR_ENV=development",
                "TUNNEL_TOKEN=unused",
            ]
        ),
        encoding="utf-8",
    )

    settings = Settings(_env_file=env_file)

    assert settings.wechat_token == "token-from-env"


def test_settings_parse_wechat_article_credentials(tmp_path: Path):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(
            [
                "LINKHARBOR_WECHAT_TOKEN=token-from-env",
                'LINKHARBOR_WECHAT_ARTICLE_CREDENTIALS={"cookie":"foo=bar; baz=qux"}',
            ]
        ),
        encoding="utf-8",
    )

    settings = Settings(_env_file=env_file)

    assert settings.wechat_article_credentials is not None
    assert settings.wechat_article_credentials.cookie == "foo=bar; baz=qux"


def test_settings_parse_media_storage_config(tmp_path: Path):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(
            [
                "LINKHARBOR_MEDIA_S3_ENABLED=true",
                "LINKHARBOR_MEDIA_S3_BUCKET=archive-assets",
                "LINKHARBOR_MEDIA_TELEGRAM_ENABLED=true",
                "LINKHARBOR_MEDIA_TELEGRAM_CHAT_ID=-100123",
            ]
        ),
        encoding="utf-8",
    )

    settings = Settings(_env_file=env_file)

    assert settings.media_s3.enabled is True
    assert settings.media_telegram.chat_id == "-100123"


def test_settings_parse_admin_credentials(tmp_path: Path):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(
            [
                "LINKHARBOR_ADMIN_USERNAME=admin",
                "LINKHARBOR_ADMIN_PASSWORD_HASH=pbkdf2_sha256$600000$c2FsdA$ZGlnaWVzdA",
                "LINKHARBOR_ADMIN_SESSION_SECRET=dev-admin-secret",
            ]
        ),
        encoding="utf-8",
    )

    settings = Settings(_env_file=env_file)

    assert settings.admin_username == "admin"
    assert settings.admin_password_hash.startswith("pbkdf2_sha256$")
    assert settings.admin_session_secret == "dev-admin-secret"
