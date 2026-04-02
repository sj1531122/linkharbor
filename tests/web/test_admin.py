import base64
import hashlib
from pathlib import Path

from fastapi.testclient import TestClient

from linkharbor.config import Settings
from linkharbor.main import create_app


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
