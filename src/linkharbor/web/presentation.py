import json
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit

from linkharbor.archive.storage import find_archive_dir
from linkharbor.config import Settings
from linkharbor.models import Entry


HOMEPAGE_VISIBLE_STATUSES = ("success", "partial_success")


@dataclass(slots=True)
class EntryPresentation:
    title: str
    source_host: str
    metadata: dict[str, Any]


def load_entry_metadata(settings: Settings, entry_id: int) -> dict[str, Any]:
    archive_dir = find_archive_dir(settings.archive_root, entry_id)
    if archive_dir is None:
        return {}

    metadata_path = archive_dir / "meta.json"
    if not metadata_path.exists():
        return {}
    return json.loads(metadata_path.read_text(encoding="utf-8"))


def build_entry_presentation(settings: Settings, entry: Entry) -> EntryPresentation:
    metadata = load_entry_metadata(settings, entry.id)
    return EntryPresentation(
        title=str(metadata.get("title") or entry.original_url),
        source_host=urlsplit(entry.original_url).netloc or entry.original_url,
        metadata=metadata,
    )
