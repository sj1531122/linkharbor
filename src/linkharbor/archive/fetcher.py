from dataclasses import dataclass
from pathlib import Path

import httpx
from playwright.sync_api import sync_playwright

from linkharbor.archive.storage import ensure_archive_dir, write_json, write_text


@dataclass(slots=True)
class SnapshotResult:
    status: str
    content_path: Path
    meta_path: Path


def fetch_static_html(url: str) -> str:
    response = httpx.get(url, follow_redirects=True, timeout=10.0)
    response.raise_for_status()
    return response.text


def render_with_playwright(url: str, archive_dir: Path) -> dict[str, Path | str]:
    rendered_path = archive_dir / "rendered.html"
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        page.goto(url, wait_until="networkidle")
        rendered_path.write_text(page.content(), encoding="utf-8")
        browser.close()
    return {"path": rendered_path, "status": "partial_success"}


def fetch_and_snapshot(url: str, archive_dir: Path) -> SnapshotResult:
    ensure_archive_dir(archive_dir)
    meta_path = archive_dir / "meta.json"

    try:
        html = fetch_static_html(url)
    except httpx.HTTPError:
        rendered = render_with_playwright(url, archive_dir)
        write_json(meta_path, {"url": url, "status": rendered["status"]})
        return SnapshotResult(
            status=str(rendered["status"]),
            content_path=Path(rendered["path"]),
            meta_path=meta_path,
        )

    page_path = write_text(archive_dir / "page.html", html)
    write_json(meta_path, {"url": url, "status": "success"})
    return SnapshotResult(status="success", content_path=page_path, meta_path=meta_path)
