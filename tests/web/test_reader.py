import json

from linkharbor.models import Entry


def _write_archive(
    settings,
    entry_id: int,
    *,
    title: str,
    readable_html: str | None = None,
    snapshot_html: str = "<article>Snapshot</article>",
):
    archive_dir = settings.archive_root / "2026" / "03" / str(entry_id)
    archive_dir.mkdir(parents=True, exist_ok=True)
    (archive_dir / "readable.html").write_text(readable_html or f"<h1>{title}</h1>", encoding="utf-8")
    (archive_dir / "content.md").write_text(f"# {title}", encoding="utf-8")
    (archive_dir / "page.html").write_text(snapshot_html, encoding="utf-8")
    (archive_dir / "meta.json").write_text(
        json.dumps(
            {
                "title": title,
                "snapshot_path": "page.html",
                "readable_path": "readable.html",
                "markdown_path": "content.md",
            }
        ),
        encoding="utf-8",
    )


def test_archive_index_lists_entries(test_client, seeded_entry):
    response = test_client.get("/")

    assert response.status_code == 200
    assert "Seeded article" in response.text
    assert "example.com" in response.text
    assert f'href="/entries/{seeded_entry.id}"' in response.text


def test_archive_index_uses_reading_home_layout(test_client, seeded_entry):
    response = test_client.get("/")

    assert response.status_code == 200
    assert 'class="home-hero"' in response.text
    assert 'class="home-feature"' in response.text
    assert 'class="story-grid"' in response.text
    assert 'name="q"' in response.text
    assert 'name="source"' not in response.text


def test_archive_index_renders_featured_story_summary_cover_and_source_host(
    test_client, session, settings, seeded_entry
):
    entry = Entry(
        original_url="https://news.example.com/feature",
        normalized_url="https://news.example.com/feature",
        status="partial_success",
    )
    session.add(entry)
    session.commit()
    _write_archive(
        settings,
        entry.id,
        title="Feature story",
        readable_html=(
            '<article><img src="assets/cover.png" alt="cover">'
            "<p>Lead paragraph for the featured story that should surface on the homepage.</p>"
            "</article>"
        ),
    )

    response = test_client.get("/")

    assert response.status_code == 200
    assert "Feature story" in response.text
    assert "Lead paragraph for the featured story" in response.text
    assert f'src="/archive/{entry.id}/assets/cover.png"' in response.text
    assert "news.example.com" in response.text
    assert "partial_success" in response.text
    assert 'action="/entries/' not in response.text


def test_archive_index_omits_summary_and_cover_blocks_when_missing(
    test_client, session, settings
):
    entry = Entry(
        original_url="https://plain.example.com/post",
        normalized_url="https://plain.example.com/post",
        status="success",
    )
    session.add(entry)
    session.commit()
    _write_archive(
        settings,
        entry.id,
        title="Plain story",
        readable_html="<article><h1>Plain story</h1></article>",
    )

    response = test_client.get("/")

    assert response.status_code == 200
    assert "Plain story" in response.text
    assert 'class="story-card-summary"' not in response.text
    assert 'class="story-card-media"' not in response.text


def test_archive_index_uses_editorial_card_class_names(test_client, seeded_entry):
    response = test_client.get("/")

    assert response.status_code == 200
    assert 'class="home-title"' in response.text
    assert 'class="story-card story-card-feature"' in response.text
    assert 'class="story-card-status"' in response.text


def test_archive_index_excludes_failed_entries_from_homepage(test_client, failed_capture):
    response = test_client.get("/")

    assert response.status_code == 200
    assert f'href="/entries/{failed_capture.entry_id}"' not in response.text


def test_failed_entry_can_be_requeued(test_client, failed_capture):
    response = test_client.post(
        f"/entries/{failed_capture.entry_id}/retry",
        follow_redirects=False,
    )

    assert response.status_code == 303


def test_failed_view_lists_failed_entries(test_client, failed_capture):
    response = test_client.get("/failed")

    assert response.status_code == 200
    assert "https://example.com/failed" in response.text


def test_failed_view_shows_retry_action_and_error_message(test_client, failed_capture):
    response = test_client.get("/failed")

    assert response.status_code == 200
    assert f'action="/entries/{failed_capture.entry_id}/retry"' in response.text
    assert "boom" in response.text


def test_failed_view_keeps_retry_controls_after_homepage_redesign(test_client, failed_capture):
    response = test_client.get("/failed")

    assert response.status_code == 200
    assert f'action="/entries/{failed_capture.entry_id}/retry"' in response.text
    assert "boom" in response.text
    assert 'class="failed-list"' in response.text


def test_entry_detail_shows_entry_content(test_client, seeded_entry):
    response = test_client.get(f"/entries/{seeded_entry.id}")

    assert response.status_code == 200
    assert "Readable" in response.text
    assert "Seeded snapshot" in response.text
    assert "Markdown" in response.text


def test_entry_detail_sanitizes_readable_html_and_sandboxes_snapshot(
    test_client, session, settings
):
    entry = Entry(
        original_url="https://example.com/scripted",
        normalized_url="https://example.com/scripted",
        status="success",
    )
    session.add(entry)
    session.commit()
    _write_archive(
        settings,
        entry.id,
        title="Scripted story",
        readable_html=(
            "<article><h1>Readable safe body</h1>"
            "<script>window.inlineReadable = true;</script></article>"
        ),
        snapshot_html=(
            "<html><body><article>Snapshot body</article>"
            "<script>window.inlineSnapshot = true;</script></body></html>"
        ),
    )

    response = test_client.get(f"/entries/{entry.id}")

    assert response.status_code == 200
    assert "Readable safe body" in response.text
    assert "<iframe" in response.text
    assert 'sandbox=""' in response.text
    assert "Snapshot body" in response.text
    assert "<script>window.inlineReadable = true;</script>" not in response.text
    assert "<script>window.inlineSnapshot = true;</script>" not in response.text


def test_entry_detail_sanitizes_wechat_snapshot_into_visible_content(
    test_client, session, settings
):
    entry = Entry(
        original_url="https://mp.weixin.qq.com/s/example-snapshot",
        normalized_url="https://mp.weixin.qq.com/s/example-snapshot",
        status="success",
    )
    session.add(entry)
    session.commit()
    _write_archive(
        settings,
        entry.id,
        title="Wechat snapshot story",
        readable_html="<article><p>Readable body</p></article>",
        snapshot_html=(
            "<html><body>"
            '<div class="rich_media">'
            "<h1>Snapshot title</h1>"
            '<div id="js_content" class="rich_media_content" style="visibility:hidden;opacity:0">'
            "<p>Snapshot body</p>"
            "</div>"
            '<script>window.snapshotBoot = true;</script>'
            "</div>"
            "</body></html>"
        ),
    )

    response = test_client.get(f"/entries/{entry.id}")

    assert response.status_code == 200
    assert "Snapshot body" in response.text
    assert "visibility:hidden" not in response.text
    assert "window.snapshotBoot" not in response.text
    assert "rich_media_content" not in response.text


def test_entry_detail_strips_presentation_attrs_from_readable_html(
    test_client, session, settings
):
    entry = Entry(
        original_url="https://example.com/styled",
        normalized_url="https://example.com/styled",
        status="success",
    )
    session.add(entry)
    session.commit()
    _write_archive(
        settings,
        entry.id,
        title="Styled story",
        readable_html=(
            '<article id="js_content" class="rich_media_content" data-track="1">'
            '<h1 style="color:red" onclick="alert(1)">Styled heading</h1>'
            '<p style="visibility:hidden">Should disappear</p>'
            '<p><a href="https://example.com/out" style="font-size:12px" data-link="1">Keep link</a></p>'
            '<img src="https://example.com/image.png" style="width:300px" data-src="lazy">'
            "</article>"
        ),
        snapshot_html="<article>Snapshot body</article>",
    )

    response = test_client.get(f"/entries/{entry.id}")

    assert response.status_code == 200
    assert "Styled heading" in response.text
    assert "Should disappear" not in response.text
    assert 'id="js_content"' not in response.text
    assert 'class="rich_media_content"' not in response.text
    assert 'data-track="1"' not in response.text
    assert 'style="color:red"' not in response.text
    assert 'onclick="alert(1)"' not in response.text
    assert 'href="https://example.com/out"' in response.text
    assert 'src="https://example.com/image.png"' in response.text


def test_entry_detail_uses_reader_focused_layout(test_client, session, settings):
    entry = Entry(
        original_url="https://example.com/focused",
        normalized_url="https://example.com/focused",
        status="success",
    )
    session.add(entry)
    session.commit()
    _write_archive(
        settings,
        entry.id,
        title="Focused story",
        readable_html="<article><h1>Focused story</h1><p>Body text</p></article>",
        snapshot_html="<article>Snapshot body</article>",
    )

    response = test_client.get(f"/entries/{entry.id}")

    assert response.status_code == 200
    assert 'class="reader-page"' in response.text
    assert 'class="reader-body"' in response.text
    assert "Focused story" in response.text
    assert f'href="{entry.original_url}"' in response.text
    assert "<details" in response.text
    assert ">Snapshot<" in response.text
    assert ">Markdown<" in response.text
    assert ">Metadata<" in response.text


def test_entry_detail_rewrites_localized_asset_paths_and_serves_archive_assets(
    test_client, session, settings
):
    entry = Entry(
        original_url="https://example.com/assets",
        normalized_url="https://example.com/assets",
        status="success",
    )
    session.add(entry)
    session.commit()
    _write_archive(
        settings,
        entry.id,
        title="Asset story",
        readable_html='<article><img src="assets/cover.png" alt="cover"></article>',
        snapshot_html="<article>Snapshot body</article>",
    )
    archive_dir = settings.archive_root / "2026" / "03" / str(entry.id)
    (archive_dir / "assets").mkdir(exist_ok=True)
    (archive_dir / "assets" / "cover.png").write_bytes(b"fake-image")

    response = test_client.get(f"/entries/{entry.id}")

    assert response.status_code == 200
    assert f'src="/archive/{entry.id}/assets/cover.png"' in response.text

    asset_response = test_client.get(f"/archive/{entry.id}/assets/cover.png")

    assert asset_response.status_code == 200
    assert asset_response.content == b"fake-image"


def test_entry_detail_promotes_deferred_image_sources_from_readable_html(
    test_client, session, settings
):
    entry = Entry(
        original_url="https://example.com/deferred-images",
        normalized_url="https://example.com/deferred-images",
        status="success",
    )
    session.add(entry)
    session.commit()
    _write_archive(
        settings,
        entry.id,
        title="Deferred image story",
        readable_html='<article><img data-src="https://example.com/deferred.png" alt="cover"></article>',
        snapshot_html="<article>Snapshot body</article>",
    )

    response = test_client.get(f"/entries/{entry.id}")

    assert response.status_code == 200
    assert 'src="https://example.com/deferred.png"' in response.text


def test_entry_detail_skips_children_of_removed_hidden_wrappers(
    test_client, session, settings
):
    entry = Entry(
        original_url="https://example.com/hidden-wrapper",
        normalized_url="https://example.com/hidden-wrapper",
        status="success",
    )
    session.add(entry)
    session.commit()
    _write_archive(
        settings,
        entry.id,
        title="Hidden wrapper story",
        readable_html=(
            "<article>"
            '<div style="display:none"><span>Hidden child</span></div>'
            "<p>Visible body</p>"
            "</article>"
        ),
        snapshot_html="<article>Snapshot body</article>",
    )

    response = test_client.get(f"/entries/{entry.id}")

    assert response.status_code == 200
    assert "Visible body" in response.text
    assert "Hidden child" not in response.text


def test_entry_detail_prefers_wechat_content_root_over_hidden_shell(
    test_client, session, settings
):
    entry = Entry(
        original_url="https://mp.weixin.qq.com/s/example",
        normalized_url="https://mp.weixin.qq.com/s/example",
        status="success",
    )
    session.add(entry)
    session.commit()
    _write_archive(
        settings,
        entry.id,
        title="Wechat shell story",
        readable_html=(
            '<div class="rich_media">'
            '<div id="js_content" class="rich_media_content" '
            'style="visibility: hidden; opacity: 0;">'
            "<p>Visible body</p>"
            "</div>"
            '<div id="wx_stream_article_slide_tip"><span>继续滑动看下一个</span></div>'
            "</div>"
        ),
        snapshot_html="<article>Snapshot body</article>",
    )

    response = test_client.get(f"/entries/{entry.id}")

    assert response.status_code == 200
    assert "Visible body" in response.text
    assert "继续滑动看下一个" not in response.text


def test_entry_detail_trims_wechat_promotional_scaffolding(
    test_client, session, settings
):
    entry = Entry(
        original_url="https://mp.weixin.qq.com/s/promo",
        normalized_url="https://mp.weixin.qq.com/s/promo",
        status="success",
    )
    session.add(entry)
    session.commit()
    _write_archive(
        settings,
        entry.id,
        title="Wechat promo story",
        readable_html=(
            '<div id="js_content" style="visibility: hidden; opacity: 0;">'
            '<p><a href="https://example.com/teaser"><img src="assets/cover.png"></a></p>'
            "<p>想看更多精彩回顾，</p>"
            "<p>请持续关注某某公众号</p>"
            "<blockquote><p>Actual intro</p></blockquote>"
            "<p>Body text</p>"
            "<p>PS. 后台回复关键词获取资料</p>"
            '<section><a href="https://example.com/related"><img src="assets/next.png"></a></section>'
            "<pre><section><p><strong>关于某号</strong></p></section></pre>"
            "</div>"
        ),
        snapshot_html="<article>Snapshot body</article>",
    )

    response = test_client.get(f"/entries/{entry.id}")

    assert response.status_code == 200
    assert "Actual intro" in response.text
    assert "Body text" in response.text
    assert "PS. 后台回复关键词获取资料" in response.text
    assert "想看更多精彩回顾" not in response.text
    assert "请持续关注某某公众号" not in response.text
    assert "关于某号" not in response.text
    assert 'href="https://example.com/related"' not in response.text


def test_archive_index_filters_by_query(test_client, session, settings, seeded_entry):
    entry = Entry(
        original_url="https://another.example/story",
        normalized_url="https://another.example/story",
        status="success",
    )
    session.add(entry)
    session.commit()
    _write_archive(settings, entry.id, title="Second story")

    response = test_client.get("/", params={"q": "Second"})

    assert response.status_code == 200
    assert "Second story" in response.text
    assert "another.example" in response.text
    assert "Seeded article" not in response.text


def test_archive_index_filters_by_source(test_client, session, settings, seeded_entry):
    entry = Entry(
        original_url="https://another.example/story",
        normalized_url="https://another.example/story",
        status="success",
    )
    session.add(entry)
    session.commit()
    _write_archive(settings, entry.id, title="Second story")

    response = test_client.get("/", params={"source": "another.example"})

    assert response.status_code == 200
    assert "Second story" in response.text
    assert "another.example" in response.text
    assert "Seeded article" not in response.text


def test_retry_resets_failed_entry_status_to_pending(test_client, session, failed_capture):
    response = test_client.post(
        f"/entries/{failed_capture.entry_id}/retry",
        follow_redirects=False,
    )

    session.expire_all()
    retried_entry = session.get(Entry, failed_capture.entry_id)

    assert response.status_code == 303
    assert retried_entry is not None
    assert retried_entry.status == "pending"
