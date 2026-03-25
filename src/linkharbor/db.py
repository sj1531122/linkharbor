from sqlalchemy import Engine, create_engine

from linkharbor.config import Settings
from linkharbor.models import Base


def get_engine(settings: Settings) -> Engine:
    return create_engine(f"sqlite:///{settings.sqlite_path}")


def bootstrap_storage(settings: Settings) -> None:
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.archive_root.mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(get_engine(settings))
