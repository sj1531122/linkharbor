import base64
import hashlib
import hmac

from fastapi import Request


ADMIN_SESSION_KEY = "linkharbor_admin_username"


def verify_admin_password(password: str, stored_hash: str) -> bool:
    try:
        scheme, iterations_text, salt_b64, digest_b64 = stored_hash.split("$", 3)
    except ValueError:
        return False

    if scheme != "pbkdf2_sha256":
        return False

    try:
        iterations = int(iterations_text)
        salt = base64.urlsafe_b64decode(_add_b64_padding(salt_b64))
    except (ValueError, TypeError):
        return False

    derived = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    encoded = base64.urlsafe_b64encode(derived).decode("ascii").rstrip("=")
    return hmac.compare_digest(encoded, digest_b64)


def log_in_admin(request: Request, username: str) -> None:
    request.session[ADMIN_SESSION_KEY] = username


def log_out_admin(request: Request) -> None:
    request.session.pop(ADMIN_SESSION_KEY, None)


def admin_is_authenticated(request: Request) -> bool:
    settings = request.app.state.settings
    return (
        settings.admin_username is not None
        and request.session.get(ADMIN_SESSION_KEY) == settings.admin_username
    )


def _add_b64_padding(value: str) -> str:
    remainder = len(value) % 4
    if remainder == 0:
        return value
    return value + ("=" * (4 - remainder))
