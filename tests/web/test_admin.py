import base64
import hashlib
import json
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from linkharbor.config import Settings
from linkharbor.db import get_engine
from linkharbor.main import create_app
from linkharbor.models import Entry


ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "swordfish"


def _hash_test_password(password: str) -> str:
    salt = b"test-admin-salt"
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 600000)
    return (
        "pbkdf2_sha256$600000$"
        + base64.urlsafe_b64encode(salt).decode("ascii").rstrip("=")
        + "$"
        + base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
    )


ADMIN_PASSWORD_HASH = _hash_test_password(ADMIN_PASSWORD)


def _make_admin_client(tmp_path: Path) -> TestClient:
    settings = Settings(
        _env_file=None,
        data_dir=tmp_path,
        sqlite_path=tmp_path / "linkharbor.db",
        archive_root=tmp_path / "archive",
        wechat_token="test-token",
        allowed_sender_ids=["sender-123"],
        admin_username=ADMIN_USERNAME,
        admin_password_hash=ADMIN_PASSWORD_HASH,
        admin_session_secret="test-admin-session-secret",
    )
    return TestClient(create_app(settings))


def _log_in(client: TestClient) -> None:
    response = client.post(
        "/admin/login",
        data={"username": ADMIN_USERNAME, "password": ADMIN_PASSWORD},
        follow_redirects=False,
    )
    assert response.status_code == 303


def _seed_entry(settings: Settings, url: str, status: str, title: str | None = None) -> Entry:
    with Session(get_engine(settings)) as session:
        entry = Entry(
            original_url=url,
            normalized_url=url,
            status=status,
        )
        session.add(entry)
        session.commit()
        session.refresh(entry)

        archive_dir = settings.archive_root / "2026" / "03" / str(entry.id)
        archive_dir.mkdir(parents=True, exist_ok=True)
        if title is not None:
            (archive_dir / "meta.json").write_text(
                json.dumps({"title": title}, ensure_ascii=False),
                encoding="utf-8",
            )
        return entry


def test_admin_entries_redirects_to_login_when_logged_out(tmp_path: Path):
    with _make_admin_client(tmp_path) as client:
        response = client.get("/admin/entries", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "/admin/login"


def test_admin_login_sets_session_and_redirects_to_entries(tmp_path: Path):
    with _make_admin_client(tmp_path) as client:
        response = client.post(
            "/admin/login",
            data={"username": ADMIN_USERNAME, "password": ADMIN_PASSWORD},
            follow_redirects=False,
        )

    assert response.status_code == 303
    assert response.headers["location"] == "/admin/entries"
    assert "session=" in response.headers["set-cookie"]


def test_admin_entries_lists_all_entries_by_default(tmp_path: Path):
    with _make_admin_client(tmp_path) as client:
        visible_entry = _seed_entry(
            client.app.state.settings,
            "https://example.com/visible",
            "success",
            title="Visible story",
        )
        failed_entry = _seed_entry(
            client.app.state.settings,
            "https://example.com/failed",
            "failed",
            title="Failed story",
        )
        _log_in(client)

        response = client.get("/admin/entries")

    assert response.status_code == 200
    assert f"/entries/{visible_entry.id}" in response.text
    assert f"/entries/{failed_entry.id}" in response.text
    assert "Visible story" in response.text
    assert "Failed story" in response.text


def test_admin_entries_scope_homepage_only_shows_visible_statuses(tmp_path: Path):
    with _make_admin_client(tmp_path) as client:
        visible_entry = _seed_entry(
            client.app.state.settings,
            "https://example.com/visible",
            "partial_success",
            title="Visible story",
        )
        _seed_entry(
            client.app.state.settings,
            "https://example.com/failed",
            "failed",
            title="Failed story",
        )
        _log_in(client)

        response = client.get("/admin/entries", params={"scope": "homepage"})

    assert response.status_code == 200
    assert f"/entries/{visible_entry.id}" in response.text
    assert "Visible story" in response.text
    assert "Failed story" not in response.text


def test_admin_single_delete_removes_entry_and_redirects(tmp_path: Path):
    with _make_admin_client(tmp_path) as client:
        entry = _seed_entry(
            client.app.state.settings,
            "https://example.com/delete-one",
            "success",
            title="Delete one",
        )
        _log_in(client)

        response = client.post(
            f"/admin/entries/{entry.id}/delete",
            follow_redirects=False,
        )

        with Session(get_engine(client.app.state.settings)) as session:
            deleted_entry = session.get(Entry, entry.id)

    assert response.status_code == 303
    assert response.headers["location"] == "/admin/entries"
    assert deleted_entry is None


def test_admin_bulk_delete_removes_selected_entries(tmp_path: Path):
    with _make_admin_client(tmp_path) as client:
        entry_a = _seed_entry(
            client.app.state.settings,
            "https://example.com/delete-a",
            "success",
            title="Delete A",
        )
        entry_b = _seed_entry(
            client.app.state.settings,
            "https://example.com/delete-b",
            "failed",
            title="Delete B",
        )
        _log_in(client)

        response = client.post(
            "/admin/entries/delete",
            data={"entry_ids": [str(entry_a.id), str(entry_b.id)]},
            follow_redirects=False,
        )

        with Session(get_engine(client.app.state.settings)) as session:
            deleted_a = session.get(Entry, entry_a.id)
            deleted_b = session.get(Entry, entry_b.id)

    assert response.status_code == 303
    assert response.headers["location"] == "/admin/entries"
    assert deleted_a is None
    assert deleted_b is None
