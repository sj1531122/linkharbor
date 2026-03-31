def test_telegram_backend_uploads_document_and_returns_replica(respx_mock, tmp_path):
    from linkharbor.media.telegram_backend import TelegramMediaBackend

    local_path = tmp_path / "cover.png"
    local_path.write_bytes(b"fake-image")

    send_document = respx_mock.post("https://api.telegram.org/bottoken/sendDocument").respond(
        200,
        json={
            "ok": True,
            "result": {
                "message_id": 42,
                "document": {
                    "file_id": "file-id",
                    "file_unique_id": "unique-id",
                },
            },
        },
    )

    backend = TelegramMediaBackend(bot_token="token", chat_id="-100123")
    replica = backend.upload(local_path=local_path, caption="entries/1/assets/cover.png")

    assert send_document.called
    assert replica.backend == "telegram"
    assert replica.telegram_message_id == "42"
    assert replica.telegram_file_id == "file-id"
    assert replica.telegram_file_unique_id == "unique-id"
