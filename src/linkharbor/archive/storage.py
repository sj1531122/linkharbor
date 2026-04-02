import json
from pathlib import Path
from typing import Any


def find_archive_dir(archive_root: Path, entry_id: int) -> Path | None:
    matches = sorted(archive_root.glob(f"*/*/{entry_id}"))
    return matches[-1] if matches else None


def ensure_archive_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def write_text(path: Path, content: str) -> Path:
    path.write_text(content, encoding="utf-8")
    return path


def write_json(path: Path, payload: dict[str, Any]) -> Path:
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    return path
