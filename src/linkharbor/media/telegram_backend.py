from pathlib import Path

import httpx

from linkharbor.models import AssetReplica


class TelegramMediaBackend:
    def __init__(self, bot_token: str, chat_id: str | None = None):
        if not bot_token:
            raise ValueError("telegram bot token is required")

        self._bot_token = bot_token
        self._chat_id = chat_id

    def _api_url(self, method: str) -> str:
        return f"https://api.telegram.org/bot{self._bot_token}/{method}"

    def upload(self, *, local_path: Path, caption: str | None = None) -> AssetReplica:
        if not self._chat_id:
            raise ValueError("telegram chat_id is required")

        payload = {"chat_id": self._chat_id}
        if caption:
            payload["caption"] = caption

        with local_path.open("rb") as document:
            response = httpx.post(
                self._api_url("sendDocument"),
                data=payload,
                files={"document": (local_path.name, document, "application/octet-stream")},
                timeout=30.0,
            )

        response.raise_for_status()
        result = response.json().get("result", {})
        document = result.get("document", {})

        return AssetReplica(
            backend="telegram",
            status="ready",
            telegram_message_id=str(result.get("message_id", "")),
            telegram_file_id=document.get("file_id"),
            telegram_file_unique_id=document.get("file_unique_id"),
        )

    def download(self, *, file_id: str) -> bytes:
        response = httpx.get(
            self._api_url("getFile"),
            params={"file_id": file_id},
            timeout=30.0,
        )
        response.raise_for_status()
        file_path = response.json().get("result", {}).get("file_path")
        if not file_path:
            raise ValueError("telegram file_path missing")

        file_response = httpx.get(
            f"https://api.telegram.org/file/bot{self._bot_token}/{file_path}",
            timeout=30.0,
        )
        file_response.raise_for_status()
        return file_response.content
