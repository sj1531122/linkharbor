from hashlib import sha1
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from linkharbor.config import Settings
from linkharbor.db import bootstrap_storage, get_engine
from linkharbor.main import create_app
from linkharbor.models import Capture, MessageLink, MessageReceipt

WECHAT_XML = Path("tests/fixtures/wechat_message.xml").read_text(encoding="utf-8")


def build_wechat_signature(token: str, timestamp: str, nonce: str) -> str:
    payload = "".join(sorted([token, timestamp, nonce]))
    return sha1(payload.encode("utf-8")).hexdigest()


def build_callback_params(
    token: str = "test-token",
    timestamp: str = "1711111111",
    nonce: str = "nonce-1",
) -> dict[str, str]:
    return {
        "signature": build_wechat_signature(token, timestamp, nonce),
        "timestamp": timestamp,
        "nonce": nonce,
    }


def test_get_callback_verification_returns_echostr(test_client):
    signature = build_wechat_signature("test-token", "1711111111", "nonce-1")
    response = test_client.get(
        "/wechat/callback",
        params={
            "signature": signature,
            "timestamp": "1711111111",
            "nonce": "nonce-1",
            "echostr": "hello-wechat",
        },
    )

    assert response.status_code == 200
    assert response.text == "hello-wechat"


def test_post_callback_from_allowed_sender_creates_pending_jobs(test_client, session):
    response = test_client.post(
        "/wechat/callback",
        params=build_callback_params(),
        content=WECHAT_XML,
        headers={"content-type": "application/xml"},
    )

    assert response.status_code == 200
    assert session.query(MessageReceipt).count() == 1
    assert session.query(MessageLink).count() == 2
    assert session.query(Capture).count() == 2


def test_post_callback_rejects_invalid_signature(test_client, session):
    response = test_client.post(
        "/wechat/callback",
        params={
            "signature": "invalid-signature",
            "timestamp": "1711111111",
            "nonce": "nonce-1",
        },
        content=WECHAT_XML,
        headers={"content-type": "application/xml"},
    )

    assert response.status_code == 403
    assert session.query(MessageReceipt).count() == 0
    assert session.query(MessageLink).count() == 0
    assert session.query(Capture).count() == 0


def test_post_callback_ignores_non_text_messages(test_client, session):
    image_message = WECHAT_XML.replace("<![CDATA[text]]>", "<![CDATA[image]]>")

    response = test_client.post(
        "/wechat/callback",
        params=build_callback_params(),
        content=image_message,
        headers={"content-type": "application/xml"},
    )

    assert response.status_code == 200
    assert session.query(MessageReceipt).count() == 0
    assert session.query(MessageLink).count() == 0
    assert session.query(Capture).count() == 0


def test_post_callback_logs_unknown_sender_id(tmp_path, caplog):
    settings = Settings(
        data_dir=tmp_path,
        sqlite_path=tmp_path / "linkharbor.db",
        archive_root=tmp_path / "archive",
        wechat_token="test-token",
        allowed_sender_ids=["someone-else"],
    )
    bootstrap_storage(settings)

    with TestClient(create_app(settings)) as client:
        response = client.post(
            "/wechat/callback",
            params=build_callback_params(),
            content=WECHAT_XML,
            headers={"content-type": "application/xml"},
        )

    with Session(get_engine(settings)) as session:
        assert response.status_code == 200
        assert session.query(MessageReceipt).count() == 0
        assert session.query(MessageLink).count() == 0
        assert session.query(Capture).count() == 0

    assert "sender-123" in caplog.text
