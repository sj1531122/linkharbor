import json

import httpx

from linkharbor.models import Capture, Entry


def test_is_wechat_article_url_matches_mp_article_links():
    from linkharbor.archive.wechat import is_wechat_article_url

    assert is_wechat_article_url("https://mp.weixin.qq.com/s?__biz=123") is True
    assert is_wechat_article_url("https://mp.weixin.qq.com/s/B9UptX1zLLNazEUOi2zqaQ") is True
    assert is_wechat_article_url("https://mp.weixin.qq.com/cgi-bin/home?t=home/index") is False
    assert is_wechat_article_url("https://example.com/post") is False


def test_detects_wechat_block_page():
    from linkharbor.archive.wechat import looks_like_wechat_block_page

    html = "<html><body>环境异常，完成验证后即可继续访问。去验证</body></html>"

    assert looks_like_wechat_block_page(html) is True


def test_wechat_block_page_detector_does_not_flag_real_article_html():
    from linkharbor.archive.wechat import looks_like_wechat_block_page

    html = "<html><body><h1>Story</h1><div id='js_content'>Real article body text.</div></body></html>"

    assert looks_like_wechat_block_page(html) is False


def test_fetcher_saves_raw_html_snapshot(tmp_path, respx_mock):
    from linkharbor.archive.fetcher import fetch_and_snapshot
    from linkharbor.config import Settings

    respx_mock.get("https://example.com/article").respond(
        200,
        text="<html><title>A</title><body>Hello</body></html>",
    )

    result = fetch_and_snapshot("https://example.com/article", tmp_path, Settings())

    assert result.status == "success"
    assert (tmp_path / "page.html").exists()
    metadata = json.loads((tmp_path / "meta.json").read_text(encoding="utf-8"))
    assert metadata["source_url"] == "https://example.com/article"
    assert metadata["status"] == "success"
    assert metadata["snapshot_path"] == "page.html"
    assert metadata["title"] == "A"


def test_fetcher_marks_partial_success_when_http_fails_but_render_succeeds(
    tmp_path, monkeypatch
):
    from linkharbor.archive.fetcher import fetch_and_snapshot
    from linkharbor.config import Settings

    def fake_static_fetch(*args, **kwargs):
        raise httpx.HTTPError("blocked")

    def fake_render(*args, **kwargs):
        rendered_path = tmp_path / "rendered.html"
        rendered_path.write_text("<html><body>Rendered</body></html>", encoding="utf-8")
        return {"path": rendered_path, "status": "partial_success"}

    monkeypatch.setattr("linkharbor.archive.fetcher.fetch_static_html", fake_static_fetch)
    monkeypatch.setattr("linkharbor.archive.fetcher.render_with_playwright", fake_render)

    result = fetch_and_snapshot("https://example.com/article", tmp_path, Settings())

    assert result.status == "partial_success"
    assert (tmp_path / "rendered.html").exists()
    metadata = json.loads((tmp_path / "meta.json").read_text(encoding="utf-8"))
    assert metadata["status"] == "partial_success"
    assert metadata["snapshot_path"] == "rendered.html"


def test_fetcher_keeps_success_when_wechat_html_is_real_article(tmp_path, respx_mock, settings):
    from linkharbor.archive.fetcher import fetch_and_snapshot

    url = "https://mp.weixin.qq.com/s?__biz=123"
    respx_mock.get(url).respond(
        200,
        text="<html><body><h1>Story</h1><div id='js_content'>Real article body</div></body></html>",
    )

    result = fetch_and_snapshot(url, tmp_path, settings)

    assert result.status == "success"
    metadata = json.loads((tmp_path / "meta.json").read_text(encoding="utf-8"))
    assert metadata["status"] == "success"
    assert "wechat_fetch_reason" not in metadata


def test_fetcher_retries_blocked_wechat_page_with_credentials(tmp_path, respx_mock, settings):
    import httpx

    from linkharbor.archive.fetcher import fetch_and_snapshot
    from linkharbor.config import WechatArticleCredentials

    url = "https://mp.weixin.qq.com/s?__biz=123"
    calls = {"count": 0}

    def responder(request: httpx.Request) -> httpx.Response:
        calls["count"] += 1
        if request.headers.get("cookie") == "foo=bar":
            return httpx.Response(
                200,
                text="<html><body><h1>Recovered</h1><div id='js_content'>Recovered article body</div></body></html>",
            )
        return httpx.Response(
            200,
            text="<html><body>环境异常，完成验证后即可继续访问。去验证</body></html>",
        )

    respx_mock.get(url).mock(side_effect=responder)
    enriched_settings = settings.model_copy(
        update={"wechat_article_credentials": WechatArticleCredentials(cookie="foo=bar")}
    )

    result = fetch_and_snapshot(url, tmp_path, enriched_settings)

    assert result.status == "success"
    assert calls["count"] == 2
    metadata = json.loads((tmp_path / "meta.json").read_text(encoding="utf-8"))
    assert metadata["wechat_blocked"] is True
    assert metadata["wechat_credentials_used"] is True
    assert metadata["wechat_fetch_reason"] == "credential_retry_succeeded"


def test_fetcher_retries_blocked_wechat_short_link_with_credentials(tmp_path, respx_mock, settings):
    import httpx

    from linkharbor.archive.fetcher import fetch_and_snapshot
    from linkharbor.config import WechatArticleCredentials

    url = "https://mp.weixin.qq.com/s/B9UptX1zLLNazEUOi2zqaQ"
    calls = {"count": 0}

    def responder(request: httpx.Request) -> httpx.Response:
        calls["count"] += 1
        if request.headers.get("cookie") == "foo=bar":
            return httpx.Response(
                200,
                text="<html><body><h1>Recovered</h1><div id='js_content'>Recovered article body</div></body></html>",
            )
        return httpx.Response(
            200,
            text="<html><body>环境异常，完成验证后即可继续访问。去验证</body></html>",
        )

    respx_mock.get(url).mock(side_effect=responder)
    enriched_settings = settings.model_copy(
        update={"wechat_article_credentials": WechatArticleCredentials(cookie="foo=bar")}
    )

    result = fetch_and_snapshot(url, tmp_path, enriched_settings)

    assert result.status == "success"
    assert calls["count"] == 2
    metadata = json.loads((tmp_path / "meta.json").read_text(encoding="utf-8"))
    assert metadata["wechat_blocked"] is True
    assert metadata["wechat_credentials_used"] is True
    assert metadata["wechat_fetch_reason"] == "credential_retry_succeeded"


def test_fetcher_marks_partial_success_for_blocked_wechat_page_without_credentials(
    tmp_path, respx_mock, settings
):
    from linkharbor.archive.fetcher import fetch_and_snapshot

    url = "https://mp.weixin.qq.com/s?__biz=123"
    respx_mock.get(url).respond(
        200,
        text="<html><body>环境异常，完成验证后即可继续访问。去验证</body></html>",
    )

    result = fetch_and_snapshot(url, tmp_path, settings)

    assert result.status == "partial_success"
    metadata = json.loads((tmp_path / "meta.json").read_text(encoding="utf-8"))
    assert metadata["wechat_blocked"] is True
    assert metadata["wechat_credentials_used"] is False
    assert metadata["wechat_fetch_reason"] == "missing_credentials"


def test_fetcher_marks_partial_success_when_wechat_retry_stays_blocked(
    tmp_path, respx_mock, settings
):
    import httpx

    from linkharbor.archive.fetcher import fetch_and_snapshot
    from linkharbor.config import WechatArticleCredentials

    url = "https://mp.weixin.qq.com/s?__biz=123"

    def responder(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            text="<html><body>环境异常，完成验证后即可继续访问。去验证</body></html>",
        )

    respx_mock.get(url).mock(side_effect=responder)
    enriched_settings = settings.model_copy(
        update={"wechat_article_credentials": WechatArticleCredentials(cookie="foo=bar")}
    )

    result = fetch_and_snapshot(url, tmp_path, enriched_settings)

    assert result.status == "partial_success"
    metadata = json.loads((tmp_path / "meta.json").read_text(encoding="utf-8"))
    assert metadata["wechat_blocked"] is True
    assert metadata["wechat_credentials_used"] is True
    assert metadata["wechat_fetch_reason"] == "blocked_after_retry"


def test_worker_processes_pending_capture(session, settings, monkeypatch):
    from linkharbor.archive.fetcher import SnapshotResult
    from linkharbor.archive.worker import run_next_capture

    entry = Entry(
        original_url="https://example.com/article",
        normalized_url="https://example.com/article",
        status="pending",
    )
    session.add(entry)
    session.flush()

    capture = Capture(entry_id=entry.id, status="pending")
    session.add(capture)
    session.commit()

    def fake_fetch(url, archive_dir, settings):
        return SnapshotResult(
            status="success",
            content_path=archive_dir / "page.html",
            meta_path=archive_dir / "meta.json",
        )

    monkeypatch.setattr("linkharbor.archive.worker.fetch_and_snapshot", fake_fetch)

    processed = run_next_capture(session, settings.archive_root, settings)

    session.refresh(capture)
    assert processed is not None
    assert capture.status == "success"


def test_worker_preserves_wechat_fetch_metadata(session, settings, monkeypatch):
    from linkharbor.archive.fetcher import SnapshotResult
    from linkharbor.archive.worker import run_next_capture

    entry = Entry(
        original_url="https://mp.weixin.qq.com/s?__biz=123",
        normalized_url="https://mp.weixin.qq.com/s?__biz=123",
        status="pending",
    )
    session.add(entry)
    session.flush()

    capture = Capture(entry_id=entry.id, status="pending")
    session.add(capture)
    session.commit()

    def fake_fetch(url, archive_dir, settings):
        page_path = archive_dir / "page.html"
        page_path.parent.mkdir(parents=True, exist_ok=True)
        page_path.write_text(
            "<html><body><h1>Recovered</h1><div id='js_content'>Recovered body</div></body></html>",
            encoding="utf-8",
        )
        meta_path = archive_dir / "meta.json"
        meta_path.write_text(
            json.dumps(
                {
                    "source_url": url,
                    "status": "success",
                    "snapshot_path": "page.html",
                    "wechat_blocked": True,
                    "wechat_credentials_used": True,
                    "wechat_fetch_reason": "credential_retry_succeeded",
                }
            ),
            encoding="utf-8",
        )
        return SnapshotResult(status="success", content_path=page_path, meta_path=meta_path)

    monkeypatch.setattr("linkharbor.archive.worker.fetch_and_snapshot", fake_fetch)

    processed = run_next_capture(session, settings.archive_root, settings)

    archive_dir = next(settings.archive_root.glob("*/*/*"))
    metadata = json.loads((archive_dir / "meta.json").read_text(encoding="utf-8"))

    assert processed is not None
    assert metadata["wechat_blocked"] is True
    assert metadata["wechat_credentials_used"] is True
    assert metadata["wechat_fetch_reason"] == "credential_retry_succeeded"
    assert metadata["readable_path"] == "readable.html"
