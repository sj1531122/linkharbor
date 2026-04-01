import json
from pathlib import Path

from linkharbor.models import Asset, AssetReplica, Capture, Entry


def test_extractor_writes_readable_html_and_markdown(tmp_path):
    from linkharbor.archive.extractor import extract_archive

    result = extract_archive(
        html=Path("tests/fixtures/sample_article.html").read_text(encoding="utf-8"),
        base_url="https://example.com/post",
        archive_dir=tmp_path,
    )

    assert result.readable_path.exists()
    assert result.markdown_path.exists()
    assert "Example heading" in result.markdown_path.read_text(encoding="utf-8")
    assert "title: Example heading" in result.markdown_path.read_text(encoding="utf-8")
    assert "original_url: https://example.com/post" in result.markdown_path.read_text(
        encoding="utf-8"
    )


def test_extractor_downloads_and_rewrites_main_images(tmp_path, respx_mock):
    from linkharbor.archive.extractor import extract_archive

    html = (
        '<html><body><article><h1>Example heading</h1>'
        '<img src="https://example.com/hero.png"></article></body></html>'
    )
    respx_mock.get("https://example.com/hero.png").respond(200, content=b"fake-image")

    extract_archive(html=html, base_url="https://example.com/post", archive_dir=tmp_path)

    assert (tmp_path / "assets" / "hero.png").exists()
    assert 'src="assets/hero.png"' in (tmp_path / "readable.html").read_text(encoding="utf-8")


def test_extractor_localizes_deferred_images_from_data_src(tmp_path, respx_mock):
    from linkharbor.archive.extractor import extract_archive

    html = (
        '<html><body><article><h1>Example heading</h1>'
        '<img data-src="https://example.com/deferred.png"></article></body></html>'
    )
    respx_mock.get("https://example.com/deferred.png").respond(200, content=b"fake-image")

    extract_archive(html=html, base_url="https://example.com/post", archive_dir=tmp_path)

    assert (tmp_path / "assets" / "deferred.png").exists()
    readable_html = (tmp_path / "readable.html").read_text(encoding="utf-8")
    assert 'src="assets/deferred.png"' in readable_html


def test_extractor_keeps_distinct_wechat_images_when_urls_share_same_path_name(tmp_path, respx_mock):
    from linkharbor.archive.extractor import extract_archive

    first_url = "https://mmbiz.qpic.cn/mmbiz_png/example/640?wx_fmt=png"
    second_url = "https://mmbiz.qpic.cn/mmbiz_jpg/example/640?wx_fmt=jpeg"
    html = (
        '<html><body><article><h1>Example heading</h1>'
        f'<img data-src="{first_url}">'
        f'<img data-src="{second_url}">'
        "</article></body></html>"
    )
    respx_mock.get(first_url).respond(200, content=b"first-image", headers={"content-type": "image/png"})
    respx_mock.get(second_url).respond(200, content=b"second-image", headers={"content-type": "image/jpeg"})

    result = extract_archive(html=html, base_url="https://example.com/post", archive_dir=tmp_path)

    local_paths = [asset.local_path for asset in result.assets]

    assert len(local_paths) == 2
    assert len(set(local_paths)) == 2
    assert (tmp_path / local_paths[0]).read_bytes() == b"first-image"
    assert (tmp_path / local_paths[1]).read_bytes() == b"second-image"


def test_extractor_skips_broken_images_and_keeps_readable_output(tmp_path, respx_mock):
    from linkharbor.archive.extractor import extract_archive

    html = (
        '<html><body><article><h1>Example heading</h1>'
        '<img src="https://example.com/missing.png"></article></body></html>'
    )
    respx_mock.get("https://example.com/missing.png").respond(404)

    result = extract_archive(html=html, base_url="https://example.com/post", archive_dir=tmp_path)

    assert result.readable_path.exists()
    assert result.assets == []
    assert 'src="https://example.com/missing.png"' in result.readable_path.read_text(encoding="utf-8")


def test_extractor_skips_data_uri_images_without_fetching(tmp_path, monkeypatch):
    from linkharbor.archive.extractor import extract_archive

    html = (
        '<html><body><article><h1>Example heading</h1>'
        '<img src="data:image/png;base64,abc123"></article></body></html>'
    )
    monkeypatch.setattr(
        "linkharbor.archive.extractor.httpx.get",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("should not fetch data urls")),
    )

    result = extract_archive(html=html, base_url="https://example.com/post", archive_dir=tmp_path)

    assert result.readable_path.exists()
    assert result.assets == []
    assert 'src="data:image/png;base64,abc123"' in result.readable_path.read_text(encoding="utf-8")


def test_extractor_prefers_main_article_over_footer_noise():
    from linkharbor.archive.extractor import extract_readable_html

    html = (
        '<html><body><div class="article"><h1>Story</h1>'
        "<p>The body paragraph is long enough to look like an article with real details "
        "about a trip across the valley at sunrise.</p>"
        "<p>The second paragraph adds more narrative detail and context about the route, "
        "weather, and timing.</p>"
        '<p>相关阅读：<a href="/a">A</a> <a href="/b">B</a> <a href="/c">C</a></p>'
        "<p>免责声明 用户协议 ICP备案号123456 广告合作</p>"
        "</div></body></html>"
    )

    readable = extract_readable_html(html, "https://example.com/post")

    assert "trip across the valley at sunrise" in readable
    assert "weather, and timing" in readable
    assert "相关阅读" not in readable
    assert "免责声明" not in readable
    assert "ICP备案号123456" not in readable


def test_extractor_keeps_main_content_without_falling_back_to_whole_page():
    from linkharbor.archive.extractor import extract_readable_html

    html = (
        '<html><body><header><nav><a href="/">Home</a><a href="/topics">Topics</a></nav></header>'
        "<main><article><h1>Main story</h1>"
        "<p>This is the main article body with enough detail to be meaningful and specific.</p>"
        "<p>Second paragraph expands the article with more context and explanation for readers.</p>"
        '</article><div class="related-links"><a href="/r1">related1</a>'
        '<a href="/r2">related2</a></div><img src="https://example.com/logo.png"></main>'
        "<footer><p>ICP 备案号 京ICP备123456号</p><p>广告合作 联系我们</p></footer>"
        "</body></html>"
    )

    readable = extract_readable_html(html, "https://example.com/post")

    assert "Main story" in readable
    assert "main article body with enough detail" in readable
    assert "Second paragraph expands the article" in readable
    assert "Home" not in readable
    assert "related1" not in readable
    assert "logo.png" not in readable
    assert "京ICP备123456号" not in readable


def test_extractor_uses_metadata_candidate_for_js_heavy_pages():
    from linkharbor.archive.extractor import extract_readable_html

    html = (
        "<html><head>"
        "<title>Summer market walk - Example</title>"
        '<meta name="description" content="A quick field note about the snacks, drinks, and crowd favorites from the weekend market.">'
        '<meta name="og:image" content="https://example.com/cover.jpg">'
        "</head><body>"
        '<div id="app"></div><footer><p>用户协议</p><p>沪ICP备13030189号</p></footer>'
        "</body></html>"
    )

    readable = extract_readable_html(html, "https://example.com/post")

    assert "Summer market walk" in readable
    assert "snacks, drinks, and crowd favorites" in readable
    assert "cover.jpg" in readable
    assert "沪ICP备13030189号" not in readable
    assert "用户协议" not in readable


def test_extractor_uses_json_ld_structured_data_for_title_body_and_image():
    from linkharbor.archive.extractor import extract_readable_html

    html = (
        "<html><head>"
        '<meta name="description" content="Thin fallback.">'
        '<script type="application/ld+json">'
        '{"headline":"Hidden story","articleBody":"This article body is long enough to outrank '
        'weak metadata and explains the full context behind the market visit in natural language.",'
        '"image":"https://example.com/hero.jpg"}'
        "</script>"
        "</head><body>"
        '<div id="app"></div><footer><p>用户协议</p></footer>'
        "</body></html>"
    )

    readable = extract_readable_html(html, "https://example.com/post")

    assert "Hidden story" in readable
    assert "full context behind the market visit" in readable
    assert "hero.jpg" in readable
    assert "Thin fallback" not in readable
    assert "用户协议" not in readable


def test_extractor_uses_inline_script_structured_data():
    from linkharbor.archive.extractor import extract_readable_html

    html = (
        "<html><head><title>Short title</title>"
        '<meta name="description" content="Short summary."></head><body>'
        "<script>"
        'window.__STATE__ = {"page": {"title": "Hidden story", "desc": "This detailed summary '
        'from inline JSON explains what happened at the market, what was worth buying, and why '
        'the crowd gathered early.", "imageList": ["https://example.com/cover.jpg"]}};'
        "</script>"
        '<div id="app"></div>'
        "</body></html>"
    )

    readable = extract_readable_html(html, "https://example.com/post")

    assert "Hidden story" in readable
    assert "what happened at the market" in readable
    assert "cover.jpg" in readable
    assert "Short summary." not in readable


def test_extractor_ignores_config_like_objects_inside_inline_json():
    from linkharbor.archive.extractor import extract_readable_html

    html = (
        "<html><body><script>"
        'window.__STATE__ = [{"appId": "abc123", "token": "secret-token", '
        '"featureFlag": true, "route": "/notes/1"}, {"title": "Hidden story", '
        '"description": "This natural language summary from a later object should be selected '
        'instead of any config payload.", "image": "https://example.com/cover.jpg"}];'
        "</script><div id=\"app\"></div></body></html>"
    )

    readable = extract_readable_html(html, "https://example.com/post")

    assert "Hidden story" in readable
    assert "later object should be selected" in readable
    assert "cover.jpg" in readable
    assert "secret-token" not in readable
    assert "featureFlag" not in readable


def test_extractor_prefers_structured_data_over_thin_metadata():
    from linkharbor.archive.extractor import extract_readable_html

    html = (
        "<html><head>"
        "<title>Thin title</title>"
        '<meta name="description" content="Too short.">'
        "</head><body><script>"
        '{"headline": "Structured story", "description": "This structured summary is substantially '
        'more informative than the thin metadata fallback and should therefore win candidate '
        'selection.", "imageUrl": "https://example.com/cover.jpg"}'
        "</script><div id=\"app\"></div></body></html>"
    )

    readable = extract_readable_html(html, "https://example.com/post")

    assert "Structured story" in readable
    assert "more informative than the thin metadata fallback" in readable
    assert "cover.jpg" in readable
    assert "Too short." not in readable


def test_worker_generates_readable_outputs_after_fetch(session, settings, monkeypatch):
    from linkharbor.archive.fetcher import SnapshotResult
    from linkharbor.archive.worker import run_next_capture

    entry = Entry(
        original_url="https://example.com/post",
        normalized_url="https://example.com/post",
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
            '<html><body><article><h1>Example heading</h1><p>Body</p></article></body></html>',
            encoding="utf-8",
        )
        meta_path = archive_dir / "meta.json"
        meta_path.write_text("{}", encoding="utf-8")
        return SnapshotResult(status="success", content_path=page_path, meta_path=meta_path)

    monkeypatch.setattr("linkharbor.archive.worker.fetch_and_snapshot", fake_fetch)

    run_next_capture(session, settings.archive_root, settings)

    archive_dir = next(settings.archive_root.glob("*/*/*"))
    assert (archive_dir / "readable.html").exists()
    assert (archive_dir / "content.md").exists()


def test_worker_persists_assets_and_enriches_archive_metadata(
    session, settings, monkeypatch, respx_mock
):
    from linkharbor.archive.fetcher import SnapshotResult
    from linkharbor.archive.worker import run_next_capture

    entry = Entry(
        original_url="https://example.com/post",
        normalized_url="https://example.com/post",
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
            (
                "<html><head><title>Example heading</title></head><body><article>"
                '<h1>Example heading</h1><p>Body</p><img src="https://example.com/hero.png">'
                "</article></body></html>"
            ),
            encoding="utf-8",
        )
        meta_path = archive_dir / "meta.json"
        meta_path.write_text(
            json.dumps(
                {
                    "source_url": url,
                    "status": "success",
                    "snapshot_path": "page.html",
                    "title": "Example heading",
                }
            ),
            encoding="utf-8",
        )
        return SnapshotResult(status="success", content_path=page_path, meta_path=meta_path)

    respx_mock.get("https://example.com/hero.png").respond(200, content=b"fake-image")
    monkeypatch.setattr("linkharbor.archive.worker.fetch_and_snapshot", fake_fetch)

    run_next_capture(session, settings.archive_root, settings)

    archive_dir = next(settings.archive_root.glob("*/*/*"))
    metadata = json.loads((archive_dir / "meta.json").read_text(encoding="utf-8"))
    markdown = (archive_dir / "content.md").read_text(encoding="utf-8")

    assert metadata["readable_path"] == "readable.html"
    assert metadata["markdown_path"] == "content.md"
    assert metadata["localized_assets"] == ["assets/hero.png"]
    assert session.query(Asset).count() == 1
    assert "title: Example heading" in markdown
    assert "snapshot_path: page.html" in markdown


def test_worker_persists_local_media_replica(session, settings, monkeypatch, respx_mock):
    from linkharbor.archive.fetcher import SnapshotResult
    from linkharbor.archive.worker import run_next_capture

    entry = Entry(
        original_url="https://example.com/post",
        normalized_url="https://example.com/post",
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
            (
                "<html><head><title>Example heading</title></head><body><article>"
                '<h1>Example heading</h1><p>Body</p><img src="https://example.com/hero.png">'
                "</article></body></html>"
            ),
            encoding="utf-8",
        )
        meta_path = archive_dir / "meta.json"
        meta_path.write_text(
            json.dumps(
                {
                    "source_url": url,
                    "status": "success",
                    "snapshot_path": "page.html",
                    "title": "Example heading",
                }
            ),
            encoding="utf-8",
        )
        return SnapshotResult(status="success", content_path=page_path, meta_path=meta_path)

    respx_mock.get("https://example.com/hero.png").respond(200, content=b"fake-image")
    monkeypatch.setattr("linkharbor.archive.worker.fetch_and_snapshot", fake_fetch)

    run_next_capture(session, settings.archive_root, settings)

    assert session.query(Asset).count() == 1
    assert (
        session.query(AssetReplica)
        .filter_by(backend="local", status="ready")
        .count()
        == 1
    )


def test_worker_marks_partial_success_when_extraction_fails_after_snapshot(
    session, settings, monkeypatch
):
    from linkharbor.archive.fetcher import SnapshotResult
    from linkharbor.archive.worker import run_next_capture

    entry = Entry(
        original_url="https://example.com/post",
        normalized_url="https://example.com/post",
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
            '<html><body><article><h1>Example heading</h1><p>Body</p></article></body></html>',
            encoding="utf-8",
        )
        meta_path = archive_dir / "meta.json"
        meta_path.write_text(
            json.dumps({"source_url": url, "status": "success", "snapshot_path": "page.html"}),
            encoding="utf-8",
        )
        return SnapshotResult(status="success", content_path=page_path, meta_path=meta_path)

    monkeypatch.setattr("linkharbor.archive.worker.fetch_and_snapshot", fake_fetch)
    monkeypatch.setattr(
        "linkharbor.archive.worker.extract_archive",
        lambda **kwargs: (_ for _ in ()).throw(RuntimeError("image download failed")),
    )

    processed = run_next_capture(session, settings.archive_root, settings)

    session.refresh(capture)
    session.refresh(entry)
    archive_dir = next(settings.archive_root.glob("*/*/*"))
    metadata = json.loads((archive_dir / "meta.json").read_text(encoding="utf-8"))

    assert processed is not None
    assert capture.status == "partial_success"
    assert capture.error == "image download failed"
    assert entry.status == "partial_success"
    assert metadata["snapshot_path"] == "page.html"
