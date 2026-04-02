import logging
import os
from pathlib import Path

from sqlalchemy import Engine, create_engine, inspect, text

from linkharbor.config import Settings
from linkharbor.models import Base


logger = logging.getLogger(__name__)


def get_engine(settings: Settings) -> Engine:
    return create_engine(f"sqlite:///{settings.sqlite_path}")


def _can_write_path(path: Path) -> bool:
    target = path if path.exists() else path.parent
    return os.access(target, os.W_OK)


def _resolve_runtime_storage_paths(settings: Settings) -> None:
    docker_data_dir = Path("/data")
    docker_sqlite_path = docker_data_dir / "linkharbor.db"
    docker_archive_root = docker_data_dir / "archive"
    if (
        settings.data_dir != docker_data_dir
        or settings.sqlite_path != docker_sqlite_path
        or settings.archive_root != docker_archive_root
    ):
        return

    if _can_write_path(settings.data_dir):
        return

    logger.warning(
        "configured docker storage paths are not writable locally; falling back to project-local data directory"
    )
    settings.data_dir = Path("data")
    settings.sqlite_path = settings.data_dir / "linkharbor.db"
    settings.archive_root = settings.data_dir / "archive"


def _backfill_asset_names(engine: Engine) -> None:
    with engine.begin() as connection:
        rows = connection.execute(
            text("SELECT id, local_path, asset_name FROM assets")
        ).mappings()
        for row in rows:
            local_path = row["local_path"]
            asset_name = row["asset_name"]
            if asset_name or not local_path:
                continue
            connection.execute(
                text("UPDATE assets SET asset_name = :asset_name WHERE id = :asset_id"),
                {"asset_name": Path(local_path).name, "asset_id": row["id"]},
            )


def _apply_sqlite_schema_updates(engine: Engine) -> None:
    inspector = inspect(engine)
    table_names = set(inspector.get_table_names())
    if "assets" not in table_names:
        return

    columns = {column["name"] for column in inspector.get_columns("assets")}
    asset_column_definitions = {
        "asset_name": "TEXT",
        "sha256": "VARCHAR(64)",
        "mime_type": "VARCHAR(255)",
        "size_bytes": "INTEGER",
    }

    with engine.begin() as connection:
        for column_name, column_definition in asset_column_definitions.items():
            if column_name in columns:
                continue
            connection.execute(text(f"ALTER TABLE assets ADD COLUMN {column_name} {column_definition}"))

    _backfill_asset_names(engine)


def bootstrap_storage(settings: Settings) -> None:
    _resolve_runtime_storage_paths(settings)
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.archive_root.mkdir(parents=True, exist_ok=True)
    engine = get_engine(settings)
    Base.metadata.create_all(engine)
    _apply_sqlite_schema_updates(engine)
