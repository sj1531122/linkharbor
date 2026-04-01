import json
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from linkharbor.config import Settings
from linkharbor.db import bootstrap_storage, get_engine
from linkharbor.intake.service import IntakeService
from linkharbor.main import create_app
from linkharbor.models import Capture, Entry


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(
        _env_file=None,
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


@pytest.fixture
def seeded_entry(session: Session, settings: Settings) -> Entry:
    entry = Entry(
        original_url="https://example.com/seeded",
        normalized_url="https://example.com/seeded",
        status="success",
    )
    session.add(entry)
    session.commit()

    archive_dir = settings.archive_root / "2026" / "03" / str(entry.id)
    archive_dir.mkdir(parents=True, exist_ok=True)
    (archive_dir / "readable.html").write_text("<h1>Seeded</h1>", encoding="utf-8")
    (archive_dir / "content.md").write_text("# Seeded", encoding="utf-8")
    (archive_dir / "page.html").write_text("<article>Seeded snapshot</article>", encoding="utf-8")
    (archive_dir / "meta.json").write_text(
        json.dumps(
            {
                "title": "Seeded article",
                "snapshot_path": "page.html",
                "readable_path": "readable.html",
                "markdown_path": "content.md",
            }
        ),
        encoding="utf-8",
    )
    return entry


@pytest.fixture
def failed_capture(session: Session) -> Capture:
    entry = Entry(
        original_url="https://example.com/failed",
        normalized_url="https://example.com/failed",
        status="failed",
    )
    session.add(entry)
    session.flush()

    capture = Capture(entry_id=entry.id, status="failed", error="boom")
    session.add(capture)
    session.commit()
    return capture
