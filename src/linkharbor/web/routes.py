from pathlib import Path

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


@router.get("/", response_class=HTMLResponse)
def archive_index(request: Request) -> HTMLResponse:
    settings = request.app.state.settings
    with Session(get_engine(settings)) as session:
        entries = session.query(Entry).order_by(Entry.id.desc()).all()
    return templates.TemplateResponse(
        request,
        "index.html",
        {"entries": entries, "title": "Archive"},
    )


@router.get("/failed", response_class=HTMLResponse)
def failed_entries(request: Request) -> HTMLResponse:
    settings = request.app.state.settings
    with Session(get_engine(settings)) as session:
        entries = session.query(Entry).filter(Entry.status == "failed").order_by(Entry.id.desc()).all()
    return templates.TemplateResponse(
        request,
        "index.html",
        {"entries": entries, "title": "Failed"},
    )


@router.get("/entries/{entry_id}", response_class=HTMLResponse)
def entry_detail(request: Request, entry_id: int) -> HTMLResponse:
    settings = request.app.state.settings
    with Session(get_engine(settings)) as session:
        entry = session.get(Entry, entry_id)

    archive_dir = _find_archive_dir(settings.archive_root, entry_id)
    readable_html = ""
    markdown_text = ""
    metadata_text = ""
    if archive_dir:
        readable_path = archive_dir / "readable.html"
        markdown_path = archive_dir / "content.md"
        metadata_path = archive_dir / "meta.json"
        if readable_path.exists():
            readable_html = readable_path.read_text(encoding="utf-8")
        if markdown_path.exists():
            markdown_text = markdown_path.read_text(encoding="utf-8")
        if metadata_path.exists():
            metadata_text = metadata_path.read_text(encoding="utf-8")

    return templates.TemplateResponse(
        request,
        "entry_detail.html",
        {
            "entry": entry,
            "readable_html": readable_html,
            "markdown_text": markdown_text,
            "metadata_text": metadata_text,
        },
    )


@router.post("/entries/{entry_id}/retry")
def retry_entry(request: Request, entry_id: int) -> RedirectResponse:
    settings = request.app.state.settings
    with Session(get_engine(settings)) as session:
        existing = (
            session.query(Capture)
            .filter(Capture.entry_id == entry_id)
            .filter(Capture.status.in_(["pending", "running"]))
            .first()
        )
        if existing is None:
            session.add(Capture(entry_id=entry_id, status="pending"))
            session.commit()
    return RedirectResponse(url="/failed", status_code=303)
