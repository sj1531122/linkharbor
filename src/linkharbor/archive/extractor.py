import hashlib
import json
import logging
import mimetypes
import re
from dataclasses import dataclass
from html import escape
from pathlib import Path
from urllib.parse import urljoin, urlparse

import httpx
import trafilatura
from bs4 import BeautifulSoup, Tag
from markdownify import markdownify
from readability import Document

from linkharbor.archive.storage import ensure_archive_dir, write_text


logger = logging.getLogger(__name__)


DROP_TAG_NAMES = {"script", "style", "noscript", "template", "svg", "canvas", "iframe"}
DROP_CONTAINER_NAMES = {"header", "footer", "nav", "aside", "form"}
BLOCK_TAG_NAMES = {"article", "main", "section", "div", "p"}
SCORABLE_TAG_NAMES = {"article", "main", "section", "div"}
NOISE_ATTR_PATTERN = re.compile(
    r"(footer|copyright|recommend|related|sidebar|toolbar|comment|login|modal|popup|"
    r"banner|advert|promo|share|social|subscribe|nav|menu)",
    re.IGNORECASE,
)
NOISE_TEXT_PATTERNS = (
    "免责声明",
    "用户协议",
    "隐私政策",
    "相关阅读",
    "相关推荐",
    "猜你喜欢",
    "广告合作",
    "备案",
    "营业执照",
    "经营许可证",
    "举报电话",
    "互联网举报",
    "自营经营者信息",
    "copyright",
    "all rights reserved",
)
STRUCTURED_TITLE_KEYS = ("title", "headline", "name")
STRUCTURED_TEXT_KEYS = ("articlebody", "description", "desc", "summary", "content", "text")
STRUCTURED_IMAGE_KEYS = (
    "image",
    "images",
    "imageurl",
    "thumbnail",
    "cover",
    "imagelist",
)
STRUCTURED_IMAGE_CHILD_KEYS = (
    "url",
    "src",
    "href",
    "contenturl",
    "thumbnailurl",
    "urldefault",
    "imageurl",
)
STRUCTURED_CONFIG_KEYS = (
    "token",
    "appid",
    "csrf",
    "experiment",
    "featureflag",
    "analytics",
    "route",
)
MAX_STRUCTURED_RECURSION_DEPTH = 6
MAX_STRUCTURED_OBJECTS = 200
MAX_STRUCTURED_SCRIPT_CHARS = 250_000
MAX_STRUCTURED_SCRIPT_VALUES = 16


@dataclass(slots=True)
class AssetRecord:
    source_url: str
    local_path: str
    asset_name: str
    sha256: str | None = None
    mime_type: str | None = None
    size_bytes: int | None = None


@dataclass(slots=True)
class ExtractionResult:
    readable_path: Path
    markdown_path: Path
    title: str | None
    assets: list[AssetRecord]


@dataclass(slots=True)
class ReadableCandidate:
    source: str
    html: str
    score: float


def _normalized_text(tag: Tag | BeautifulSoup) -> str:
    return " ".join(fragment.strip() for fragment in tag.stripped_strings if fragment.strip())


def _noise_keyword_hits(text: str) -> int:
    lowered = text.lower()
    return sum(lowered.count(pattern.lower()) for pattern in NOISE_TEXT_PATTERNS)


def _normalize_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _link_density(tag: Tag | BeautifulSoup) -> float:
    text = _normalized_text(tag)
    if not text:
        return 0.0
    link_text = " ".join(
        _normalized_text(anchor) for anchor in tag.find_all("a") if _normalized_text(anchor)
    )
    return len(link_text) / max(len(text), 1)


def _attr_text(tag: Tag) -> str:
    attrs = tag.attrs or {}
    class_attr = attrs.get("class", [])
    if isinstance(class_attr, str):
        class_names = class_attr
    else:
        class_names = " ".join(class_attr)
    return " ".join(
        filter(
            None,
            [
                class_names,
                attrs.get("id", ""),
                attrs.get("role", ""),
                attrs.get("aria-label", ""),
            ],
        )
    )


def _remove_noise_nodes(soup: BeautifulSoup) -> BeautifulSoup:
    for tag in list(soup.find_all(DROP_TAG_NAMES)):
        tag.decompose()

    for tag in list(soup.find_all(True)):
        if tag.name in {"html", "body"}:
            continue
        if tag.name in DROP_CONTAINER_NAMES:
            tag.decompose()
            continue
        if NOISE_ATTR_PATTERN.search(_attr_text(tag)):
            tag.decompose()

    for tag in list(soup.find_all(BLOCK_TAG_NAMES)):
        if tag.name in {"html", "body"}:
            continue

        text = _normalized_text(tag)
        if not text and not tag.find("img"):
            tag.decompose()
            continue

        if tag.name == "p" and _noise_keyword_hits(text) and len(text) < 220:
            tag.decompose()
            continue

        if _noise_keyword_hits(text) >= 2 and len(text) < 260 and not tag.find("img"):
            tag.decompose()
            continue

        if _link_density(tag) > 0.45 and len(text) < 180 and not tag.find("img"):
            tag.decompose()

    return soup


def _score_content_block(tag: Tag | BeautifulSoup) -> float:
    text = _normalized_text(tag)
    text_length = len(text)
    image_count = len(tag.find_all("img"))
    if text_length < 80 and image_count == 0:
        return -1_000.0

    paragraph_count = sum(
        1 for paragraph in tag.find_all("p") if len(_normalized_text(paragraph)) >= 40
    )
    link_density = _link_density(tag)
    noise_hits = _noise_keyword_hits(text)
    separator_penalty = text.count("|") * 80
    heading_bonus = 60 if tag.find(["h1", "h2", "h3"]) else 0
    tag_bonus = {
        "article": 180,
        "main": 120,
        "section": 70,
        "div": 20,
    }.get(getattr(tag, "name", ""), 0)

    score = float(text_length)
    score += paragraph_count * 140
    score += image_count * 140
    score += heading_bonus
    score += tag_bonus
    score -= link_density * 700
    score -= noise_hits * 240
    score -= separator_penalty
    score -= len(tag.find_all("a")) * 8

    if paragraph_count == 0:
        score -= 20 if image_count else 120
    if text_length < 40 and image_count:
        score -= 20
    return score


def _extract_dom_candidate(html: str) -> str | None:
    soup = _remove_noise_nodes(BeautifulSoup(html, "html.parser"))
    best_tag: Tag | None = None
    best_score = float("-inf")

    for tag in soup.find_all(SCORABLE_TAG_NAMES):
        score = _score_content_block(tag)
        if score > best_score:
            best_score = score
            best_tag = tag

    if best_tag is not None and best_score > 0:
        return str(best_tag)

    body = soup.body
    if body is not None and _score_content_block(body) > 0:
        return str(body)
    return None


def _render_article_candidate(
    *, title: str | None = None, text: str | None = None, image_url: str | None = None
) -> str | None:
    if not any([title, text, image_url]):
        return None

    fragments = ["<article>"]
    if title:
        fragments.append(f"<h1>{escape(title)}</h1>")
    if text:
        fragments.append(f"<p>{escape(text)}</p>")
    if image_url:
        fragments.append(f'<img src="{escape(image_url, quote=True)}">')
    fragments.append("</article>")
    return "".join(fragments)


def _meta_content(soup: BeautifulSoup, attribute: str, names: tuple[str, ...]) -> str | None:
    for name in names:
        tag = soup.find("meta", attrs={attribute: name})
        if tag and tag.get("content"):
            return tag["content"].strip()
    return None


def _extract_metadata_candidate(html: str) -> str | None:
    soup = BeautifulSoup(html, "html.parser")
    title = (
        _meta_content(soup, "property", ("og:title", "twitter:title"))
        or _meta_content(soup, "name", ("og:title", "twitter:title"))
        or extract_title(html)
    )
    description = (
        _meta_content(soup, "property", ("og:description", "twitter:description"))
        or _meta_content(soup, "name", ("description", "og:description", "twitter:description"))
    )
    image_url = (
        _meta_content(soup, "property", ("og:image", "twitter:image"))
        or _meta_content(soup, "name", ("og:image", "twitter:image"))
    )

    if not any([description, image_url]):
        return None

    return _render_article_candidate(title=title, text=description, image_url=image_url)


def _try_parse_json(text: str) -> object | None:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        sanitized = re.sub(
            r"(?<=[:\[,])\s*undefined(?=\s*[,}\]])",
            " null",
            text,
        )
        try:
            return json.loads(sanitized)
        except json.JSONDecodeError:
            return None


def _extract_json_values_from_script(script_text: str) -> list[object]:
    values: list[object] = []
    text = script_text.strip()
    if not text:
        return values

    if len(text) > MAX_STRUCTURED_SCRIPT_CHARS:
        text = text[:MAX_STRUCTURED_SCRIPT_CHARS]

    full_value = _try_parse_json(text)
    if full_value is not None:
        values.append(full_value)
        return values

    decoder = json.JSONDecoder()
    index = 0
    while index < len(text) and len(values) < MAX_STRUCTURED_SCRIPT_VALUES:
        if text[index] not in "{[":
            index += 1
            continue
        try:
            value, end = decoder.raw_decode(
                re.sub(
                    r"(?<=[:\[,])\s*undefined(?=\s*[,}\]])",
                    " null",
                    text,
                ),
                index,
            )
        except json.JSONDecodeError:
            index += 1
            continue
        values.append(value)
        index = end
    return values


def _iter_nested_objects(value: object) -> list[dict[str, object]]:
    objects: list[dict[str, object]] = []
    stack: list[tuple[object, int]] = [(value, 0)]

    while stack and len(objects) < MAX_STRUCTURED_OBJECTS:
        current, depth = stack.pop()
        if depth > MAX_STRUCTURED_RECURSION_DEPTH:
            continue
        if isinstance(current, dict):
            objects.append(current)
            for item in reversed(list(current.values())):
                stack.append((item, depth + 1))
        elif isinstance(current, list):
            for item in reversed(current[:50]):
                stack.append((item, depth + 1))

    return objects


def _contains_text_chars(text: str, minimum: int) -> bool:
    return len(re.findall(r"[A-Za-z\u4e00-\u9fff]", text)) >= minimum


def _looks_like_natural_text(text: str) -> bool:
    cleaned = _normalize_whitespace(text)
    return len(cleaned) >= 40 and _contains_text_chars(cleaned, 12)


def _looks_like_title(text: str) -> bool:
    cleaned = _normalize_whitespace(text)
    return 3 <= len(cleaned) <= 200 and _contains_text_chars(cleaned, 2)


def _looks_like_url(value: str) -> bool:
    stripped = value.strip()
    if not stripped or " " in stripped:
        return False
    return stripped.startswith(("http://", "https://", "//", "/"))


def _text_candidates_from_value(value: object) -> list[str]:
    if isinstance(value, str):
        cleaned = _normalize_whitespace(value)
        return [cleaned] if cleaned else []
    if isinstance(value, list):
        candidates: list[str] = []
        for item in value[:10]:
            candidates.extend(_text_candidates_from_value(item))
        return candidates
    return []


def _image_candidate_from_value(value: object, depth: int = 0) -> str | None:
    if depth > 4:
        return None
    if isinstance(value, str):
        return value.strip() if _looks_like_url(value) else None
    if isinstance(value, list):
        for item in value[:10]:
            candidate = _image_candidate_from_value(item, depth + 1)
            if candidate:
                return candidate
        return None
    if isinstance(value, dict):
        lowered_items = {str(key).lower(): item for key, item in value.items()}
        for key in STRUCTURED_IMAGE_CHILD_KEYS:
            if key in lowered_items:
                candidate = _image_candidate_from_value(lowered_items[key], depth + 1)
                if candidate:
                    return candidate
        for item in lowered_items.values():
            candidate = _image_candidate_from_value(item, depth + 1)
            if candidate:
                return candidate
    return None


def _extract_structured_payload(obj: dict[str, object]) -> tuple[str | None, str, str | None] | None:
    lowered_items = {str(key).lower(): value for key, value in obj.items()}
    config_hits = sum(
        1 for key in lowered_items if any(config_key in key for config_key in STRUCTURED_CONFIG_KEYS)
    )

    title_candidates: list[str] = []
    text_candidates: list[str] = []
    image_url: str | None = None

    for key, value in lowered_items.items():
        if key in STRUCTURED_TITLE_KEYS:
            title_candidates.extend(_text_candidates_from_value(value))
        if key in STRUCTURED_TEXT_KEYS:
            text_candidates.extend(_text_candidates_from_value(value))
        if key in STRUCTURED_IMAGE_KEYS and image_url is None:
            image_url = _image_candidate_from_value(value)

    title = next(
        (candidate for candidate in sorted(title_candidates, key=len, reverse=True) if _looks_like_title(candidate)),
        None,
    )
    text = next(
        (candidate for candidate in sorted(text_candidates, key=len, reverse=True) if _looks_like_natural_text(candidate)),
        None,
    )

    if text is None:
        return None
    if config_hits >= 2 and len(text) < 120:
        return None
    return title, text, image_url


def _extract_structured_data_candidates(html: str) -> list[str]:
    soup = BeautifulSoup(html, "html.parser")
    candidate_html: list[str] = []
    seen_candidates: set[str] = set()

    script_values: list[object] = []
    for script in soup.find_all("script"):
        script_text = script.string or script.get_text()
        if not script_text:
            continue

        if script.get("type") == "application/ld+json":
            value = _try_parse_json(script_text)
            if value is not None:
                script_values.append(value)
            continue

        script_values.extend(_extract_json_values_from_script(script_text))

    for value in script_values:
        for obj in _iter_nested_objects(value):
            payload = _extract_structured_payload(obj)
            if payload is None:
                continue
            title, text, image_url = payload
            rendered = _render_article_candidate(title=title, text=text, image_url=image_url)
            if rendered and rendered not in seen_candidates:
                seen_candidates.add(rendered)
                candidate_html.append(rendered)

    return candidate_html


def _build_readable_candidates(html: str, base_url: str) -> list[ReadableCandidate]:
    candidates: list[ReadableCandidate] = []

    trafilatura_html = trafilatura.extract(
        html,
        url=base_url,
        output_format="html",
        include_images=True,
    )
    if trafilatura_html:
        candidates.append(
            ReadableCandidate(
                source="trafilatura",
                html=trafilatura_html,
                score=_score_content_block(BeautifulSoup(trafilatura_html, "html.parser")),
            )
        )

    readability_html = Document(html).summary()
    if readability_html:
        candidates.append(
            ReadableCandidate(
                source="readability",
                html=readability_html,
                score=_score_content_block(BeautifulSoup(readability_html, "html.parser")),
            )
        )

    metadata_html = _extract_metadata_candidate(html)
    if metadata_html:
        candidates.append(
            ReadableCandidate(
                source="metadata",
                html=metadata_html,
                score=_score_content_block(BeautifulSoup(metadata_html, "html.parser")),
            )
        )

    for structured_html in _extract_structured_data_candidates(html):
        candidates.append(
            ReadableCandidate(
                source="structured-data",
                html=structured_html,
                score=_score_content_block(BeautifulSoup(structured_html, "html.parser")),
            )
        )

    dom_html = _extract_dom_candidate(html)
    if dom_html:
        candidates.append(
            ReadableCandidate(
                source="dom",
                html=dom_html,
                score=_score_content_block(BeautifulSoup(dom_html, "html.parser")),
            )
        )

    return candidates


def extract_readable_html(html: str, base_url: str) -> str:
    candidates = _build_readable_candidates(html, base_url)
    if candidates:
        best_candidate = max(candidates, key=lambda candidate: candidate.score)
        return best_candidate.html
    return html


def extract_title(html: str) -> str | None:
    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.string if soup.title and soup.title.string else None
    if title:
        return title.strip()

    heading = soup.find("h1")
    if heading:
        return heading.get_text(strip=True) or None
    return None


def _guess_asset_extension(filename: str, content_type: str | None) -> str:
    if Path(filename).suffix:
        return ""
    if not content_type:
        return ""
    guessed = mimetypes.guess_extension(content_type.split(";", 1)[0].strip())
    return guessed or ""


def _build_asset_filename(
    asset_url: str,
    *,
    content_type: str | None,
    assigned_filenames: dict[str, str],
    used_filenames: set[str],
) -> str:
    cached = assigned_filenames.get(asset_url)
    if cached is not None:
        return cached

    parsed = urlparse(asset_url)
    original_name = Path(parsed.path).name or "image"
    extension = _guess_asset_extension(original_name, content_type)
    if extension and not Path(original_name).suffix:
        filename = f"{original_name}{extension}"
    else:
        filename = original_name

    if filename in used_filenames:
        stem = Path(filename).stem or "image"
        suffix = Path(filename).suffix
        filename = f"{stem}-{hashlib.sha256(asset_url.encode('utf-8')).hexdigest()[:8]}{suffix}"

    assigned_filenames[asset_url] = filename
    used_filenames.add(filename)
    return filename


def localize_images(
    readable_html: str, base_url: str, archive_dir: Path
) -> tuple[str, list[AssetRecord]]:
    soup = BeautifulSoup(readable_html, "html.parser")
    assets_dir = ensure_archive_dir(archive_dir / "assets")
    assets: list[AssetRecord] = []
    assigned_filenames: dict[str, str] = {}
    used_filenames: set[str] = set()

    for image in soup.find_all("img"):
        src = image.get("src") or image.get("data-src")
        if not src:
            continue
        asset_url = urljoin(base_url, src)
        if asset_url.startswith("data:"):
            continue
        try:
            response = httpx.get(asset_url, follow_redirects=True, timeout=10.0)
            response.raise_for_status()
            content = response.content
            filename = _build_asset_filename(
                asset_url,
                content_type=response.headers.get("content-type"),
                assigned_filenames=assigned_filenames,
                used_filenames=used_filenames,
            )
            target_path = assets_dir / filename
            target_path.write_bytes(content)
        except (httpx.HTTPError, OSError):
            logger.warning("failed to localize image asset_url=%s", asset_url)
            continue
        image["src"] = f"assets/{filename}"
        if "data-src" in image.attrs:
            del image.attrs["data-src"]
        assets.append(
            AssetRecord(
                source_url=asset_url,
                local_path=f"assets/{filename}",
                asset_name=filename,
                sha256=hashlib.sha256(content).hexdigest(),
                mime_type=response.headers.get("content-type") or mimetypes.guess_type(filename)[0],
                size_bytes=len(content),
            )
        )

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
