from dataclasses import dataclass
from pathlib import Path

import httpx
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

from linkharbor.archive.storage import ensure_archive_dir, write_json, write_text


@dataclass(slots=True)
class SnapshotResult:
    status: str
    content_path: Path
    meta_path: Path


def extract_title(html: str) -> str | None:
    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.string if soup.title and soup.title.string else None
    if title:
        return title.strip()

    heading = soup.find("h1")
    if heading:
        return heading.get_text(strip=True) or None
    return None


def build_snapshot_metadata(url: str, status: str, snapshot_path: Path, html: str) -> dict[str, str]:
    metadata = {
        "source_url": url,
        "status": status,
        "snapshot_path": snapshot_path.name,
    }
    title = extract_title(html)
    if title:
        metadata["title"] = title
    return metadata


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
        rendered_path = Path(rendered["path"])
        rendered_html = rendered_path.read_text(encoding="utf-8")
        write_json(
            meta_path,
            build_snapshot_metadata(
                url=url,
                status=str(rendered["status"]),
                snapshot_path=rendered_path,
                html=rendered_html,
            ),
        )
        return SnapshotResult(
            status=str(rendered["status"]),
            content_path=rendered_path,
            meta_path=meta_path,
        )

    page_path = write_text(archive_dir / "page.html", html)
    write_json(
        meta_path,
        build_snapshot_metadata(
            url=url,
            status="success",
            snapshot_path=page_path,
            html=html,
        ),
    )
    return SnapshotResult(status="success", content_path=page_path, meta_path=meta_path)
