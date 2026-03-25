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
    assert {"message_receipts", "entries", "captures", "assets", "message_links"} <= table_names
