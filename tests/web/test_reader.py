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
    assert seeded_entry.original_url in response.text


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
    assert entry.original_url in response.text
    assert seeded_entry.original_url not in response.text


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
    assert entry.original_url in response.text
    assert seeded_entry.original_url not in response.text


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
