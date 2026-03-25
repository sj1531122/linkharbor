from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from linkharbor.config import Settings
from linkharbor.db import bootstrap_storage, get_engine
from linkharbor.intake.service import IntakeService
from linkharbor.main import create_app


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(
        data_dir=tmp_path,
        sqlite_path=tmp_path / "linkharbor.db",
        archive_root=tmp_path / "archive",
        wechat_token="test-token",
        allowed_sender_ids=["sender-123"],
    )


@pytest.fixture
def session(settings: Settings) -> Generator[Session, None, None]:
    bootstrap_storage(settings)
    engine = get_engine(settings)
    with Session(engine) as db_session:
        yield db_session


@pytest.fixture
def test_client(settings: Settings) -> Generator[TestClient, None, None]:
    with TestClient(create_app(settings)) as client:
        yield client


@pytest.fixture
def intake_service(session: Session, settings: Settings) -> IntakeService:
    return IntakeService(session, settings.allowed_sender_ids)
