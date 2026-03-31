import base64
import os
import struct
from hashlib import sha1
from pathlib import Path

from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from linkharbor.config import Settings
from linkharbor.db import bootstrap_storage, get_engine
from linkharbor.main import create_app
from linkharbor.models import Capture, MessageLink, MessageReceipt

WECHAT_XML = Path("tests/fixtures/wechat_message.xml").read_text(encoding="utf-8")
WECHAT_APP_ID = "wx-test-appid"
WECHAT_ENCODING_AES_KEY = "MDEyMzQ1Njc4OWFiY2RlZjAxMjM0NTY3ODlhYmNkZWY"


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


def build_encrypted_wechat_signature(token: str, timestamp: str, nonce: str, encrypted: str) -> str:
    payload = "".join(sorted([token, timestamp, nonce, encrypted]))
    return sha1(payload.encode("utf-8")).hexdigest()


def encrypt_wechat_payload(plaintext: str, *, app_id: str = WECHAT_APP_ID) -> str:
    key = base64.b64decode(f"{WECHAT_ENCODING_AES_KEY}=")
    payload = (
        os.urandom(16)
        + struct.pack("!I", len(plaintext.encode("utf-8")))
        + plaintext.encode("utf-8")
        + app_id.encode("utf-8")
    )
    padder = padding.PKCS7(256).padder()
    padded = padder.update(payload) + padder.finalize()
    cipher = Cipher(algorithms.AES(key), modes.CBC(key[:16]))
    encryptor = cipher.encryptor()
    return base64.b64encode(encryptor.update(padded) + encryptor.finalize()).decode("utf-8")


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


def test_get_callback_verification_decrypts_aes_echostr(tmp_path):
    settings = Settings(
        data_dir=tmp_path,
        sqlite_path=tmp_path / "linkharbor.db",
        archive_root=tmp_path / "archive",
        wechat_token="test-token",
        allowed_sender_ids=["sender-123"],
        wechat_app_id=WECHAT_APP_ID,
        wechat_encoding_aes_key=WECHAT_ENCODING_AES_KEY,
    )
    echostr = encrypt_wechat_payload("hello-wechat")
    timestamp = "1711111111"
    nonce = "nonce-1"

    with TestClient(create_app(settings)) as client:
        response = client.get(
            "/wechat/callback",
            params={
                "signature": build_wechat_signature("test-token", timestamp, nonce),
                "timestamp": timestamp,
                "nonce": nonce,
                "echostr": echostr,
                "encrypt_type": "aes",
                "msg_signature": build_encrypted_wechat_signature("test-token", timestamp, nonce, echostr),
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


def test_post_callback_accepts_encrypted_messages(tmp_path):
    settings = Settings(
        data_dir=tmp_path,
        sqlite_path=tmp_path / "linkharbor.db",
        archive_root=tmp_path / "archive",
        wechat_token="test-token",
        allowed_sender_ids=["sender-123"],
        wechat_app_id=WECHAT_APP_ID,
        wechat_encoding_aes_key=WECHAT_ENCODING_AES_KEY,
    )
    bootstrap_storage(settings)
    timestamp = "1711111111"
    nonce = "nonce-1"
    encrypted = encrypt_wechat_payload(WECHAT_XML)
    encrypted_body = (
        "<xml>"
        f"<ToUserName><![CDATA[gh_linkharbor]]></ToUserName><Encrypt><![CDATA[{encrypted}]]></Encrypt>"
        "</xml>"
    )

    with TestClient(create_app(settings)) as client:
        response = client.post(
            "/wechat/callback",
            params={
                "signature": build_wechat_signature("test-token", timestamp, nonce),
                "timestamp": timestamp,
                "nonce": nonce,
                "encrypt_type": "aes",
                "msg_signature": build_encrypted_wechat_signature("test-token", timestamp, nonce, encrypted),
            },
            content=encrypted_body,
            headers={"content-type": "application/xml"},
        )

    with Session(get_engine(settings)) as session:
        assert response.status_code == 200
        assert session.query(MessageReceipt).count() == 1
        assert session.query(MessageLink).count() == 2
        assert session.query(Capture).count() == 2


def test_post_callback_rejects_invalid_encrypted_signature(tmp_path):
    settings = Settings(
        data_dir=tmp_path,
        sqlite_path=tmp_path / "linkharbor.db",
        archive_root=tmp_path / "archive",
        wechat_token="test-token",
        allowed_sender_ids=["sender-123"],
        wechat_app_id=WECHAT_APP_ID,
        wechat_encoding_aes_key=WECHAT_ENCODING_AES_KEY,
    )
    bootstrap_storage(settings)
    encrypted = encrypt_wechat_payload(WECHAT_XML)
    encrypted_body = (
        "<xml>"
        f"<ToUserName><![CDATA[gh_linkharbor]]></ToUserName><Encrypt><![CDATA[{encrypted}]]></Encrypt>"
        "</xml>"
    )

    with TestClient(create_app(settings)) as client:
        response = client.post(
            "/wechat/callback",
            params={
                "signature": build_wechat_signature("test-token", "1711111111", "nonce-1"),
                "timestamp": "1711111111",
                "nonce": "nonce-1",
                "encrypt_type": "aes",
                "msg_signature": "invalid-signature",
            },
            content=encrypted_body,
            headers={"content-type": "application/xml"},
        )

    with Session(get_engine(settings)) as session:
        assert response.status_code == 403
        assert session.query(MessageReceipt).count() == 0
        assert session.query(MessageLink).count() == 0
        assert session.query(Capture).count() == 0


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


def test_post_callback_rejects_malformed_xml_with_400(test_client, session):
    response = test_client.post(
        "/wechat/callback",
        params=build_callback_params(),
        content="<xml",
        headers={"content-type": "application/xml"},
    )

    assert response.status_code == 400
    assert session.query(MessageReceipt).count() == 0
    assert session.query(MessageLink).count() == 0
    assert session.query(Capture).count() == 0


def test_post_callback_rejects_invalid_create_time_with_400(test_client, session):
    invalid_message = WECHAT_XML.replace("<CreateTime>1711111111</CreateTime>", "<CreateTime>nope</CreateTime>")

    response = test_client.post(
        "/wechat/callback",
        params=build_callback_params(),
        content=invalid_message,
        headers={"content-type": "application/xml"},
    )

    assert response.status_code == 400
    assert session.query(MessageReceipt).count() == 0
    assert session.query(MessageLink).count() == 0
    assert session.query(Capture).count() == 0
