from hashlib import sha1


def verify_signature(token: str, timestamp: str, nonce: str, signature: str) -> bool:
    payload = "".join(sorted([token, timestamp, nonce]))
    expected = sha1(payload.encode("utf-8")).hexdigest()
    return expected == signature
