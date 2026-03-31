from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

from linkharbor.archive.wechat import (
    build_wechat_request_headers,
    is_wechat_article_url,
    looks_like_wechat_block_page,
)
from linkharbor.archive.storage import ensure_archive_dir, write_json, write_text
from linkharbor.config import Settings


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


def build_snapshot_metadata(
    url: str,
    status: str,
    snapshot_path: Path,
    html: str,
    extra_metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    metadata: dict[str, Any] = {
        "source_url": url,
        "status": status,
        "snapshot_path": snapshot_path.name,
    }
    title = extract_title(html)
    if title:
        metadata["title"] = title
    if extra_metadata:
        metadata.update(extra_metadata)
    return metadata


def fetch_static_html(url: str, headers: dict[str, str] | None = None) -> str:
    response = httpx.get(url, follow_redirects=True, timeout=10.0, headers=headers)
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


def _write_html_snapshot(
    *,
    url: str,
    archive_dir: Path,
    meta_path: Path,
    status: str,
    html: str,
    extra_metadata: dict[str, Any] | None = None,
) -> SnapshotResult:
    page_path = write_text(archive_dir / "page.html", html)
    write_json(
        meta_path,
        build_snapshot_metadata(
            url=url,
            status=status,
            snapshot_path=page_path,
            html=html,
            extra_metadata=extra_metadata,
        ),
    )
    return SnapshotResult(status=status, content_path=page_path, meta_path=meta_path)


def fetch_and_snapshot(url: str, archive_dir: Path, settings: Settings) -> SnapshotResult:
    ensure_archive_dir(archive_dir)
    meta_path = archive_dir / "meta.json"
    is_wechat_article = is_wechat_article_url(url)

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

    if not is_wechat_article or not looks_like_wechat_block_page(html):
        return _write_html_snapshot(
            url=url,
            archive_dir=archive_dir,
            meta_path=meta_path,
            status="success",
            html=html,
        )

    credentials = settings.wechat_article_credentials
    if credentials is None:
        return _write_html_snapshot(
            url=url,
            archive_dir=archive_dir,
            meta_path=meta_path,
            status="partial_success",
            html=html,
            extra_metadata={
                "wechat_blocked": True,
                "wechat_credentials_used": False,
                "wechat_fetch_reason": "missing_credentials",
            },
        )

    try:
        retried_html = fetch_static_html(url, headers=build_wechat_request_headers(credentials))
    except httpx.HTTPError:
        return _write_html_snapshot(
            url=url,
            archive_dir=archive_dir,
            meta_path=meta_path,
            status="partial_success",
            html=html,
            extra_metadata={
                "wechat_blocked": True,
                "wechat_credentials_used": True,
                "wechat_fetch_reason": "blocked_after_retry",
            },
        )

    if looks_like_wechat_block_page(retried_html):
        return _write_html_snapshot(
            url=url,
            archive_dir=archive_dir,
            meta_path=meta_path,
            status="partial_success",
            html=retried_html,
            extra_metadata={
                "wechat_blocked": True,
                "wechat_credentials_used": True,
                "wechat_fetch_reason": "blocked_after_retry",
            },
        )

    return _write_html_snapshot(
        url=url,
        archive_dir=archive_dir,
        meta_path=meta_path,
        status="success",
        html=retried_html,
        extra_metadata={
            "wechat_blocked": True,
            "wechat_credentials_used": True,
            "wechat_fetch_reason": "credential_retry_succeeded",
        },
    )
