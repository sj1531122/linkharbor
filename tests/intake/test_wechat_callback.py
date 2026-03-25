from hashlib import sha1
from pathlib import Path

from linkharbor.models import Capture, MessageLink, MessageReceipt

WECHAT_XML = Path("tests/fixtures/wechat_message.xml").read_text(encoding="utf-8")


def build_wechat_signature(token: str, timestamp: str, nonce: str) -> str:
    payload = "".join(sorted([token, timestamp, nonce]))
    return sha1(payload.encode("utf-8")).hexdigest()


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
        content=WECHAT_XML,
        headers={"content-type": "application/xml"},
    )

    assert response.status_code == 200
    assert session.query(MessageReceipt).count() == 1
    assert session.query(MessageLink).count() == 2
    assert session.query(Capture).count() == 2
