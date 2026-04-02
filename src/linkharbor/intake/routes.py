import logging

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from linkharbor.db import get_engine
from linkharbor.intake.crypto import (
    WeChatCryptoError,
    decrypt_payload,
    extract_encrypted_payload,
    verify_encrypted_signature,
)
from linkharbor.intake.parser import MessageParseError, parse_message
from linkharbor.intake.service import IntakeService
from linkharbor.intake.signature import verify_signature


router = APIRouter()
logger = logging.getLogger(__name__)


def _require_aes_settings(request: Request) -> tuple[str, str]:
    settings = request.app.state.settings
    if not settings.wechat_app_id or not settings.wechat_encoding_aes_key:
        raise HTTPException(status_code=400, detail="wechat aes settings are not configured")
    return settings.wechat_app_id, settings.wechat_encoding_aes_key


@router.get("/wechat/callback", response_class=PlainTextResponse)
def verify_wechat_callback(
    request: Request,
    timestamp: str,
    nonce: str,
    echostr: str,
    signature: str | None = None,
    encrypt_type: str | None = None,
    msg_signature: str | None = None,
) -> str:
    settings = request.app.state.settings
    if encrypt_type == "aes":
        app_id, encoding_aes_key = _require_aes_settings(request)
        if not verify_encrypted_signature(
            settings.wechat_token,
            timestamp,
            nonce,
            echostr,
            msg_signature,
        ):
            return ""
        try:
            return decrypt_payload(
                echostr,
                encoding_aes_key=encoding_aes_key,
                app_id=app_id,
            )
        except WeChatCryptoError:
            return ""

    if not verify_signature(settings.wechat_token, timestamp, nonce, signature):
        return ""
    return echostr


@router.post("/wechat/callback", response_class=PlainTextResponse)
async def receive_wechat_callback(
    request: Request,
    timestamp: str,
    nonce: str,
    signature: str | None = None,
    encrypt_type: str | None = None,
    msg_signature: str | None = None,
) -> str:
    settings = request.app.state.settings
    body = (await request.body()).decode("utf-8")
    if encrypt_type == "aes":
        app_id, encoding_aes_key = _require_aes_settings(request)
        try:
            encrypted = extract_encrypted_payload(body)
        except WeChatCryptoError as exc:
            logger.warning("rejected encrypted wechat callback during payload extraction: %s", exc)
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        if not verify_encrypted_signature(
            settings.wechat_token,
            timestamp,
            nonce,
            encrypted,
            msg_signature,
        ):
            raise HTTPException(status_code=403, detail="invalid signature")
        try:
            body = decrypt_payload(
                encrypted,
                encoding_aes_key=encoding_aes_key,
                app_id=app_id,
            )
        except WeChatCryptoError as exc:
            logger.warning("rejected encrypted wechat callback during decrypt: %s", exc)
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    elif not verify_signature(settings.wechat_token, timestamp, nonce, signature):
        raise HTTPException(status_code=403, detail="invalid signature")

    try:
        parsed = parse_message(body)
    except MessageParseError as exc:
        logger.warning("rejected invalid wechat callback payload: %s", exc)
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    with Session(get_engine(settings)) as session:
        IntakeService(session, settings.allowed_sender_ids).ingest(body, parsed)

    return "success"
