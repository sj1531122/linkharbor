import base64
import binascii
import struct
import xml.etree.ElementTree as ET
from hashlib import sha1

from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes


class WeChatCryptoError(ValueError):
    pass


def verify_encrypted_signature(
    token: str,
    timestamp: str,
    nonce: str,
    encrypted: str,
    msg_signature: str | None,
) -> bool:
    if not msg_signature:
        return False
    payload = "".join(sorted([token, timestamp, nonce, encrypted]))
    return sha1(payload.encode("utf-8")).hexdigest() == msg_signature


def extract_encrypted_payload(xml_text: str) -> str:
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise WeChatCryptoError("invalid encrypted callback payload") from exc

    encrypted = root.findtext("Encrypt", default="")
    if not encrypted:
        raise WeChatCryptoError("missing encrypted payload")
    return encrypted


def decrypt_payload(encrypted: str, *, encoding_aes_key: str, app_id: str) -> str:
    try:
        key = base64.b64decode(f"{encoding_aes_key}=")
        cipher_bytes = base64.b64decode(encrypted, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise WeChatCryptoError("invalid encrypted payload") from exc

    if len(key) != 32:
        raise WeChatCryptoError("invalid encoding aes key")

    cipher = Cipher(algorithms.AES(key), modes.CBC(key[:16]))
    decryptor = cipher.decryptor()
    padded = decryptor.update(cipher_bytes) + decryptor.finalize()

    try:
        unpadder = padding.PKCS7(256).unpadder()
        payload = unpadder.update(padded) + unpadder.finalize()
    except ValueError as exc:
        raise WeChatCryptoError("invalid encrypted payload") from exc

    if len(payload) < 20:
        raise WeChatCryptoError("invalid encrypted payload")

    message_length = struct.unpack("!I", payload[16:20])[0]
    message_end = 20 + message_length
    if len(payload) < message_end:
        raise WeChatCryptoError("invalid encrypted payload")

    message = payload[20:message_end]
    payload_app_id = payload[message_end:].decode("utf-8")
    if payload_app_id != app_id:
        raise WeChatCryptoError("invalid app id")

    return message.decode("utf-8")
