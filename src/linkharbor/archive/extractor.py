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
class ExtractionResult:
    readable_path: Path
    markdown_path: Path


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


def localize_images(readable_html: str, base_url: str, archive_dir: Path) -> str:
    soup = BeautifulSoup(readable_html, "html.parser")
    assets_dir = ensure_archive_dir(archive_dir / "assets")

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

    return str(soup)


def build_markdown(readable_html: str, base_url: str) -> str:
    body = markdownify(readable_html)
    frontmatter = (
        "---\n"
        f"source_url: {base_url}\n"
        "capture_status: success\n"
        "---\n\n"
    )
    return frontmatter + body


def extract_archive(html: str, base_url: str, archive_dir: Path) -> ExtractionResult:
    ensure_archive_dir(archive_dir)
    readable_html = extract_readable_html(html, base_url)
    localized_html = localize_images(readable_html, base_url, archive_dir)

    readable_path = write_text(archive_dir / "readable.html", localized_html)
    markdown_path = write_text(
        archive_dir / "content.md",
        build_markdown(localized_html, base_url),
    )
    return ExtractionResult(readable_path=readable_path, markdown_path=markdown_path)
