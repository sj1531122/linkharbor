from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from linkharbor.db import get_engine
from linkharbor.intake.parser import parse_message
from linkharbor.intake.service import IntakeService
from linkharbor.intake.signature import verify_signature


router = APIRouter()


@router.get("/wechat/callback", response_class=PlainTextResponse)
def verify_wechat_callback(
    request: Request,
    signature: str,
    timestamp: str,
    nonce: str,
    echostr: str,
) -> str:
    settings = request.app.state.settings
    if not verify_signature(settings.wechat_token, timestamp, nonce, signature):
        return ""
    return echostr


@router.post("/wechat/callback", response_class=PlainTextResponse)
async def receive_wechat_callback(
    request: Request,
    signature: str,
    timestamp: str,
    nonce: str,
) -> str:
    settings = request.app.state.settings
    if not verify_signature(settings.wechat_token, timestamp, nonce, signature):
        raise HTTPException(status_code=403, detail="invalid signature")

    body = (await request.body()).decode("utf-8")
    parsed = parse_message(body)

    with Session(get_engine(settings)) as session:
        IntakeService(session, settings.allowed_sender_ids).ingest(body, parsed)

    return "success"
