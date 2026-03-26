from pathlib import Path

from linkharbor.models import Capture, Entry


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

    def fake_fetch(url, archive_dir):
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

    run_next_capture(session, settings.archive_root)

    archive_dir = next(settings.archive_root.glob("*/*/*"))
    assert (archive_dir / "readable.html").exists()
    assert (archive_dir / "content.md").exists()
