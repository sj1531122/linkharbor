import json
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from bs4 import BeautifulSoup
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from linkharbor.config import Settings
from linkharbor.db import get_engine
from linkharbor.media.service import MediaService
from linkharbor.models import Capture, Entry


router = APIRouter()
templates = Jinja2Templates(
    directory=str(Path(__file__).resolve().parents[1] / "templates")
)
SAFE_CONTENT_ATTRS = {"href", "src", "alt", "title"}
WECHAT_PROMO_PREFIXES = ("想看更多", "请持续关注")
WECHAT_TAIL_MARKERS = ("关于", "微信扫一扫", "关注该公众号", "继续滑动看下一个")
HOME_SUMMARY_MAX_CHARS = 220


@dataclass(slots=True)
class HomeEntryCard:
    entry_id: int
    entry_url: str
    title: str
    summary: str | None
    cover_url: str | None
    source_host: str
    status: str


def _find_archive_dir(archive_root: Path, entry_id: int) -> Path | None:
    matches = list(archive_root.glob(f"*/*/{entry_id}"))
    return matches[0] if matches else None


def _load_entry_metadata(archive_root: Path, entry_id: int) -> dict:
    archive_dir = _find_archive_dir(archive_root, entry_id)
    if archive_dir is None:
        return {}

    metadata_path = archive_dir / "meta.json"
    if not metadata_path.exists():
        return {}
    return json.loads(metadata_path.read_text(encoding="utf-8"))


def _load_archive_text(
    archive_root: Path,
    entry_id: int,
    filename: str,
) -> str:
    archive_dir = _find_archive_dir(archive_root, entry_id)
    if archive_dir is None:
        return ""
    target = archive_dir / filename
    if not target.exists():
        return ""
    return target.read_text(encoding="utf-8")


def _rewrite_local_asset_urls(container: BeautifulSoup, entry_id: int) -> None:
    for element in container.find_all(True):
        for attr_name in ("src", "href"):
            value = element.get(attr_name)
            if not value or not isinstance(value, str):
                continue
            lowered = value.lower()
            if lowered.startswith(("http://", "https://", "/", "#", "data:", "javascript:")):
                continue
            element[attr_name] = f"/archive/{entry_id}/{value.lstrip('./')}"


def _select_display_root(container: BeautifulSoup):
    wechat_content = container.find(id="js_content")
    if wechat_content is not None:
        return wechat_content
    return container


def _node_text(element) -> str:
    return element.get_text(" ", strip=True)


def _is_image_only_node(element) -> bool:
    return bool(element.find("img")) and not _node_text(element)


def _trim_wechat_promotional_scaffolding(display_root) -> None:
    children = [child for child in list(display_root.children) if getattr(child, "name", None)]
    if len(children) >= 3 and _is_image_only_node(children[0]):
        if all(_node_text(child).startswith(prefix) for child, prefix in zip(children[1:3], WECHAT_PROMO_PREFIXES)):
            for child in children[:3]:
                child.decompose()

    for child in [child for child in list(display_root.children) if getattr(child, "name", None)]:
        if _node_text(child).startswith(WECHAT_PROMO_PREFIXES):
            child.decompose()

    children = [child for child in list(display_root.children) if getattr(child, "name", None)]
    tail_start = next(
        (
            index + 1
            for index, child in enumerate(children)
            if _node_text(child).startswith(("PS.", "PS："))
        ),
        None,
    )
    if tail_start is None:
        return

    for child in children[tail_start:]:
        text = _node_text(child)
        if _is_image_only_node(child) or text.startswith(WECHAT_TAIL_MARKERS):
            child.decompose()


def _sanitize_display_html(html: str, *, entry_id: int | None = None) -> str:
    if not html:
        return ""

    soup = BeautifulSoup(html, "html.parser")
    for tag in soup.find_all(["script", "iframe", "object", "embed", "link", "meta", "base"]):
        tag.decompose()

    container = soup.body or soup
    display_root = _select_display_root(container)
    if getattr(display_root, "get", None) and display_root.get("id") == "js_content":
        _trim_wechat_promotional_scaffolding(display_root)
    for element in list(display_root.find_all(True)):
        attrs = getattr(element, "attrs", None)
        if not isinstance(attrs, dict):
            continue

        if element.name == "img" and not attrs.get("src"):
            deferred_src = attrs.get("data-src")
            if isinstance(deferred_src, str) and deferred_src.strip():
                attrs["src"] = deferred_src.strip()

        style_attr = attrs.get("style")
        style_text = " ".join(style_attr) if isinstance(style_attr, list) else str(style_attr or "")
        normalized_style = style_text.replace(" ", "").lower()
        if any(
            marker in normalized_style
            for marker in ("display:none", "visibility:hidden", "opacity:0")
        ):
            element.decompose()
            continue

        for attr_name, attr_value in list(attrs.items()):
            if attr_name.lower().startswith("on"):
                del attrs[attr_name]
                continue
            lowered_attr = attr_name.lower()
            if lowered_attr in {"href", "src"}:
                attr_text = " ".join(attr_value) if isinstance(attr_value, list) else str(attr_value)
                if attr_text.lstrip().lower().startswith("javascript:"):
                    del attrs[attr_name]
                continue
            if lowered_attr.startswith("data-") or lowered_attr in {"class", "id", "style", "role", "tabindex"}:
                del attrs[attr_name]
                continue
            if lowered_attr not in SAFE_CONTENT_ATTRS:
                del attrs[attr_name]

    for element in list(display_root.find_all(True)):
        if element.name in {"img", "br", "hr"}:
            continue
        if not element.get_text(strip=True) and not element.find("img"):
            element.decompose()

    if entry_id is not None:
        _rewrite_local_asset_urls(display_root, entry_id)

    return display_root.decode_contents()


def _normalize_home_text(text: str) -> str:
    return " ".join(text.split())


def _truncate_home_summary(text: str, limit: int = HOME_SUMMARY_MAX_CHARS) -> str:
    if len(text) <= limit:
        return text
    trimmed = text[: limit - 1].rsplit(" ", 1)[0].strip()
    if not trimmed:
        trimmed = text[: limit - 1].strip()
    return f"{trimmed}…"


def _extract_home_title(readable_html: str) -> str | None:
    sanitized = _sanitize_display_html(readable_html)
    if not sanitized:
        return None

    soup = BeautifulSoup(f"<article>{sanitized}</article>", "html.parser")
    heading = soup.find(["h1", "h2", "h3"])
    if heading is None:
        return None

    text = _normalize_home_text(heading.get_text(" ", strip=True))
    return text or None


def _extract_home_summary(readable_html: str) -> str | None:
    sanitized = _sanitize_display_html(readable_html)
    if not sanitized:
        return None

    soup = BeautifulSoup(f"<article>{sanitized}</article>", "html.parser")
    for node in soup.find_all(["p", "blockquote", "li"]):
        text = _normalize_home_text(node.get_text(" ", strip=True))
        if len(text) >= 40:
            return _truncate_home_summary(text)
    return None


def _extract_home_cover_url(readable_html: str, *, entry_id: int) -> str | None:
    sanitized = _sanitize_display_html(readable_html, entry_id=entry_id)
    if not sanitized:
        return None

    soup = BeautifulSoup(f"<article>{sanitized}</article>", "html.parser")
    image = soup.find("img", src=True)
    if image is None:
        return None

    src = image.get("src")
    if not isinstance(src, str):
        return None
    return src or None


def _build_home_entry_card(settings: Settings, entry: Entry) -> HomeEntryCard:
    metadata = _load_entry_metadata(settings.archive_root, entry.id)
    readable_path = str(metadata.get("readable_path") or "readable.html")
    readable_html = _load_archive_text(settings.archive_root, entry.id, readable_path)
    title = metadata.get("title") or _extract_home_title(readable_html) or entry.original_url

    return HomeEntryCard(
        entry_id=entry.id,
        entry_url=f"/entries/{entry.id}",
        title=title,
        summary=_extract_home_summary(readable_html),
        cover_url=_extract_home_cover_url(readable_html, entry_id=entry.id),
        source_host=urlsplit(entry.original_url).netloc or entry.original_url,
        status=entry.status,
    )


def _entry_matches(entry: Entry, metadata: dict, query: str, source: str) -> bool:
    if query:
        haystack = " ".join(
            filter(
                None,
                [
                    entry.original_url,
                    entry.normalized_url,
                    metadata.get("title"),
                ],
            )
        ).lower()
        if query.lower() not in haystack:
            return False

    if source:
        host = urlsplit(entry.original_url).netloc.lower()
        if source.lower() not in host:
            return False

    return True


def _latest_failed_captures(session: Session, entry_ids: list[int]) -> dict[int, Capture]:
    if not entry_ids:
        return {}

    captures = (
        session.query(Capture)
        .filter(Capture.entry_id.in_(entry_ids))
        .filter(Capture.status == "failed")
        .order_by(Capture.id.desc())
        .all()
    )
    latest_by_entry: dict[int, Capture] = {}
    for capture in captures:
        latest_by_entry.setdefault(capture.entry_id, capture)
    return latest_by_entry


@router.get("/", response_class=HTMLResponse)
def archive_index(request: Request) -> HTMLResponse:
    settings = request.app.state.settings
    query = request.query_params.get("q", "").strip()
    source = request.query_params.get("source", "").strip()
    with Session(get_engine(settings)) as session:
        entries = session.query(Entry).order_by(Entry.id.desc()).all()

    filtered_entries: list[Entry] = []
    for entry in entries:
        metadata = _load_entry_metadata(settings.archive_root, entry.id)
        if _entry_matches(entry, metadata, query, source):
            filtered_entries.append(entry)

    cards = [_build_home_entry_card(settings, entry) for entry in filtered_entries]
    featured_card = cards[0] if cards else None
    story_cards = cards[1:] if len(cards) > 1 else []

    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "featured_card": featured_card,
            "story_cards": story_cards,
            "q": query,
            "source": source,
            "active_nav": "archive",
        },
    )


@router.get("/failed", response_class=HTMLResponse)
def failed_entries(request: Request) -> HTMLResponse:
    settings = request.app.state.settings
    query = request.query_params.get("q", "").strip()
    source = request.query_params.get("source", "").strip()
    with Session(get_engine(settings)) as session:
        entries = session.query(Entry).filter(Entry.status == "failed").order_by(Entry.id.desc()).all()
        failed_details = _latest_failed_captures(session, [entry.id for entry in entries])

    filtered_entries: list[Entry] = []
    for entry in entries:
        metadata = _load_entry_metadata(settings.archive_root, entry.id)
        if _entry_matches(entry, metadata, query, source):
            filtered_entries.append(entry)

    return templates.TemplateResponse(
        request,
        "failed.html",
        {
            "entries": filtered_entries,
            "title": "Failed",
            "q": query,
            "source": source,
            "failed_details": failed_details,
            "active_nav": "failed",
        },
    )


@router.get("/entries/{entry_id}", response_class=HTMLResponse)
def entry_detail(request: Request, entry_id: int) -> HTMLResponse:
    settings = request.app.state.settings
    with Session(get_engine(settings)) as session:
        entry = session.get(Entry, entry_id)

    archive_dir = _find_archive_dir(settings.archive_root, entry_id)
    readable_html = ""
    snapshot_srcdoc = ""
    markdown_text = ""
    metadata_text = ""
    display_title = entry.original_url if entry is not None else f"Entry {entry_id}"
    if archive_dir:
        readable_path = archive_dir / "readable.html"
        markdown_path = archive_dir / "content.md"
        metadata_path = archive_dir / "meta.json"
        metadata: dict = {}
        if readable_path.exists():
            readable_html = _sanitize_display_html(
                readable_path.read_text(encoding="utf-8"),
                entry_id=entry_id,
            )
        if markdown_path.exists():
            markdown_text = markdown_path.read_text(encoding="utf-8")
        if metadata_path.exists():
            metadata_text = metadata_path.read_text(encoding="utf-8")
            metadata = json.loads(metadata_text)
            display_title = metadata.get("title") or display_title
            snapshot_path = metadata.get("snapshot_path")
            if snapshot_path and (archive_dir / snapshot_path).exists():
                snapshot_srcdoc = _sanitize_display_html(
                    (archive_dir / snapshot_path).read_text(encoding="utf-8"),
                    entry_id=entry_id,
                )

    return templates.TemplateResponse(
        request,
        "entry_detail.html",
        {
            "entry": entry,
            "display_title": display_title,
            "readable_html": readable_html,
            "snapshot_srcdoc": snapshot_srcdoc,
            "markdown_text": markdown_text,
            "metadata_text": metadata_text,
        },
    )


@router.get("/archive/{entry_id}/{asset_path:path}")
def archive_asset(request: Request, entry_id: int, asset_path: str) -> FileResponse:
    settings = request.app.state.settings
    if asset_path.startswith("assets/"):
        with Session(get_engine(settings)) as session:
            resolved_asset = MediaService(settings).resolve_asset(session, entry_id, Path(asset_path).name)
        if resolved_asset is not None:
            if resolved_asset.file_path is not None:
                return FileResponse(resolved_asset.file_path)
            if resolved_asset.redirect_url is not None:
                return RedirectResponse(url=resolved_asset.redirect_url)

    archive_dir = _find_archive_dir(settings.archive_root, entry_id)
    if archive_dir is None:
        raise HTTPException(status_code=404, detail="archive not found")

    root = archive_dir.resolve()
    target = (archive_dir / asset_path).resolve()
    if root not in target.parents and target != root:
        raise HTTPException(status_code=404, detail="asset not found")
    if not target.is_file():
        raise HTTPException(status_code=404, detail="asset not found")

    return FileResponse(target)


@router.get("/media/{entry_id}/{asset_name}")
def media_asset(request: Request, entry_id: int, asset_name: str) -> Response:
    settings = request.app.state.settings
    with Session(get_engine(settings)) as session:
        resolved_asset = MediaService(settings).resolve_asset(session, entry_id, asset_name)
    if resolved_asset is None:
        raise HTTPException(status_code=404, detail="asset not found")
    if resolved_asset.file_path is not None:
        return FileResponse(resolved_asset.file_path)
    if resolved_asset.redirect_url is not None:
        return RedirectResponse(url=resolved_asset.redirect_url)
    raise HTTPException(status_code=404, detail="asset not found")


@router.post("/entries/{entry_id}/retry")
def retry_entry(request: Request, entry_id: int) -> RedirectResponse:
    settings = request.app.state.settings
    with Session(get_engine(settings)) as session:
        entry = session.get(Entry, entry_id)
        existing = (
            session.query(Capture)
            .filter(Capture.entry_id == entry_id)
            .filter(Capture.status.in_(["pending", "running"]))
            .first()
        )
        if entry is not None and existing is None:
            entry.status = "pending"
            session.add(Capture(entry_id=entry_id, status="pending"))
            session.commit()
    return RedirectResponse(url="/failed", status_code=303)
