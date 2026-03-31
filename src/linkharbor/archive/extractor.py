from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urljoin, urlparse

import httpx
import trafilatura
from bs4 import BeautifulSoup
from markdownify import markdownify
from readability import Document

from linkharbor.archive.storage import ensure_archive_dir, write_text


@dataclass(slots=True)
class AssetRecord:
    source_url: str
    local_path: str


@dataclass(slots=True)
class ExtractionResult:
    readable_path: Path
    markdown_path: Path
    title: str | None
    assets: list[AssetRecord]


def extract_readable_html(html: str, base_url: str) -> str:
    extracted = trafilatura.extract(
        html,
        url=base_url,
        output_format="html",
        include_images=True,
    )
    if extracted:
        if "<img" not in extracted and "<img" in html:
            return html
        return extracted
    return Document(html).summary()


def extract_title(html: str) -> str | None:
    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.string if soup.title and soup.title.string else None
    if title:
        return title.strip()

    heading = soup.find("h1")
    if heading:
        return heading.get_text(strip=True) or None
    return None


def localize_images(
    readable_html: str, base_url: str, archive_dir: Path
) -> tuple[str, list[AssetRecord]]:
    soup = BeautifulSoup(readable_html, "html.parser")
    assets_dir = ensure_archive_dir(archive_dir / "assets")
    assets: list[AssetRecord] = []

    for image in soup.find_all("img"):
        src = image.get("src")
        if not src:
            continue
        asset_url = urljoin(base_url, src)
        filename = Path(urlparse(asset_url).path).name or "image.bin"
        target_path = assets_dir / filename
        response = httpx.get(asset_url, follow_redirects=True, timeout=10.0)
        response.raise_for_status()
        target_path.write_bytes(response.content)
        image["src"] = f"assets/{filename}"
        assets.append(AssetRecord(source_url=asset_url, local_path=f"assets/{filename}"))

    return str(soup), assets


def build_markdown(
    readable_html: str,
    *,
    title: str | None,
    source_url: str,
    original_url: str,
    capture_status: str,
    capture_time: str | None,
    snapshot_path: str | None,
    readable_path: str,
    markdown_path: str,
    localized_assets: list[str],
) -> str:
    body = markdownify(readable_html)
    frontmatter_lines = ["---"]
    if title:
        frontmatter_lines.append(f"title: {title}")
    frontmatter_lines.append(f"source_url: {source_url}")
    frontmatter_lines.append(f"original_url: {original_url}")
    frontmatter_lines.append(f"capture_status: {capture_status}")
    if capture_time:
        frontmatter_lines.append(f"capture_time: {capture_time}")
    if snapshot_path:
        frontmatter_lines.append(f"snapshot_path: {snapshot_path}")
    frontmatter_lines.append(f"readable_path: {readable_path}")
    frontmatter_lines.append(f"markdown_path: {markdown_path}")
    if localized_assets:
        frontmatter_lines.append("localized_assets:")
        frontmatter_lines.extend(f"  - {path}" for path in localized_assets)
    frontmatter_lines.append("---")
    frontmatter = "\n".join(frontmatter_lines) + "\n\n"
    return frontmatter + body


def extract_archive(
    html: str,
    base_url: str,
    archive_dir: Path,
    *,
    capture_status: str = "success",
    capture_time: str | None = None,
    snapshot_path: str | None = None,
    original_url: str | None = None,
) -> ExtractionResult:
    ensure_archive_dir(archive_dir)
    readable_html = extract_readable_html(html, base_url)
    localized_html, assets = localize_images(readable_html, base_url, archive_dir)
    title = extract_title(html) or extract_title(localized_html)

    readable_path = write_text(archive_dir / "readable.html", localized_html)
    markdown_path = write_text(
        archive_dir / "content.md",
        build_markdown(
            localized_html,
            title=title,
            source_url=base_url,
            original_url=original_url or base_url,
            capture_status=capture_status,
            capture_time=capture_time,
            snapshot_path=snapshot_path,
            readable_path=readable_path.name,
            markdown_path="content.md",
            localized_assets=[asset.local_path for asset in assets],
        ),
    )
    return ExtractionResult(
        readable_path=readable_path,
        markdown_path=markdown_path,
        title=title,
        assets=assets,
    )
