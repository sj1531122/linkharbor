import json

import httpx

from linkharbor.models import Capture, Entry


def test_fetcher_saves_raw_html_snapshot(tmp_path, respx_mock):
    from linkharbor.archive.fetcher import fetch_and_snapshot

    respx_mock.get("https://example.com/article").respond(
        200,
        text="<html><title>A</title><body>Hello</body></html>",
    )

    result = fetch_and_snapshot("https://example.com/article", tmp_path)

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

    def fake_static_fetch(*args, **kwargs):
        raise httpx.HTTPError("blocked")

    def fake_render(*args, **kwargs):
        rendered_path = tmp_path / "rendered.html"
        rendered_path.write_text("<html><body>Rendered</body></html>", encoding="utf-8")
        return {"path": rendered_path, "status": "partial_success"}

    monkeypatch.setattr("linkharbor.archive.fetcher.fetch_static_html", fake_static_fetch)
    monkeypatch.setattr("linkharbor.archive.fetcher.render_with_playwright", fake_render)

    result = fetch_and_snapshot("https://example.com/article", tmp_path)

    assert result.status == "partial_success"
    assert (tmp_path / "rendered.html").exists()
    metadata = json.loads((tmp_path / "meta.json").read_text(encoding="utf-8"))
    assert metadata["status"] == "partial_success"
    assert metadata["snapshot_path"] == "rendered.html"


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

    def fake_fetch(url, archive_dir):
        return SnapshotResult(
            status="success",
            content_path=archive_dir / "page.html",
            meta_path=archive_dir / "meta.json",
        )

    monkeypatch.setattr("linkharbor.archive.worker.fetch_and_snapshot", fake_fetch)

    processed = run_next_capture(session, settings.archive_root)

    session.refresh(capture)
    assert processed is not None
    assert capture.status == "success"
