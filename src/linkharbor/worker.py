import time

from sqlalchemy.orm import Session

from linkharbor.archive.worker import run_next_capture
from linkharbor.config import Settings
from linkharbor.db import bootstrap_storage, get_engine


def run_worker(
    settings: Settings,
    *,
    poll_interval: float | None = None,
    max_loops: int | None = None,
) -> None:
    bootstrap_storage(settings)
    engine = get_engine(settings)
    interval = poll_interval if poll_interval is not None else settings.worker_poll_interval_seconds

    loop_count = 0
    while max_loops is None or loop_count < max_loops:
        with Session(engine) as session:
            capture = run_next_capture(session, settings.archive_root, settings)
        if capture is None:
            time.sleep(interval)
        loop_count += 1


def main() -> int:
    run_worker(Settings())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
