import json
from pathlib import Path
from urllib.parse import urlsplit

from bs4 import BeautifulSoup
from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from linkharbor.db import get_engine
from linkharbor.models import Capture, Entry


router = APIRouter()
templates = Jinja2Templates(
    directory=str(Path(__file__).resolve().parents[1] / "templates")
)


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


def _sanitize_display_html(html: str) -> str:
    if not html:
        return ""

    soup = BeautifulSoup(html, "html.parser")
    for tag in soup.find_all(["script", "iframe", "object", "embed", "link", "meta", "base"]):
        tag.decompose()

    container = soup.body or soup
    for element in container.find_all(True):
        for attr_name, attr_value in list(element.attrs.items()):
            if attr_name.lower().startswith("on"):
                del element.attrs[attr_name]
                continue
            if attr_name.lower() in {"href", "src"}:
                attr_text = " ".join(attr_value) if isinstance(attr_value, list) else str(attr_value)
                if attr_text.lstrip().lower().startswith("javascript:"):
                    del element.attrs[attr_name]

    return container.decode_contents()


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

    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "entries": filtered_entries,
            "title": "Archive",
            "q": query,
            "source": source,
            "failed_details": {},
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
        "index.html",
        {
            "entries": filtered_entries,
            "title": "Failed",
            "q": query,
            "source": source,
            "failed_details": failed_details,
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
    if archive_dir:
        readable_path = archive_dir / "readable.html"
        markdown_path = archive_dir / "content.md"
        metadata_path = archive_dir / "meta.json"
        metadata: dict = {}
        if readable_path.exists():
            readable_html = _sanitize_display_html(readable_path.read_text(encoding="utf-8"))
        if markdown_path.exists():
            markdown_text = markdown_path.read_text(encoding="utf-8")
        if metadata_path.exists():
            metadata_text = metadata_path.read_text(encoding="utf-8")
            metadata = json.loads(metadata_text)
            snapshot_path = metadata.get("snapshot_path")
            if snapshot_path and (archive_dir / snapshot_path).exists():
                snapshot_srcdoc = (archive_dir / snapshot_path).read_text(encoding="utf-8")

    return templates.TemplateResponse(
        request,
        "entry_detail.html",
        {
            "entry": entry,
            "readable_html": readable_html,
            "snapshot_srcdoc": snapshot_srcdoc,
            "markdown_text": markdown_text,
            "metadata_text": metadata_text,
        },
    )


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
