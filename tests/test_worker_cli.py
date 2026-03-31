from linkharbor.models import Capture


def test_run_worker_polls_and_sleeps_between_idle_cycles(settings, monkeypatch):
    from linkharbor.worker import run_worker

    calls: list[tuple[object, object]] = []
    sleeps: list[float] = []
    responses = [Capture(id=1, entry_id=1, status="success"), None, None]

    def fake_run_next_capture(session, archive_root, settings):
        calls.append((session, archive_root, settings))
        return responses.pop(0)

    monkeypatch.setattr("linkharbor.worker.run_next_capture", fake_run_next_capture)
    monkeypatch.setattr("linkharbor.worker.time.sleep", sleeps.append)

    run_worker(settings, max_loops=3)

    assert len(calls) == 3
    assert calls[0][1] == settings.archive_root
    assert calls[0][2] == settings
    assert sleeps == [settings.worker_poll_interval_seconds, settings.worker_poll_interval_seconds]


def test_run_worker_uses_override_poll_interval(settings, monkeypatch):
    from linkharbor.worker import run_worker

    sleeps: list[float] = []

    monkeypatch.setattr("linkharbor.worker.run_next_capture", lambda session, archive_root, settings: None)
    monkeypatch.setattr("linkharbor.worker.time.sleep", sleeps.append)

    run_worker(settings, poll_interval=0.25, max_loops=1)

    assert sleeps == [0.25]


def test_run_worker_syncs_pending_media_replicas(settings, monkeypatch):
    from linkharbor.worker import run_worker

    events: list[str] = []

    monkeypatch.setattr("linkharbor.worker.run_next_capture", lambda *args: None)
    monkeypatch.setattr(
        "linkharbor.worker.sync_pending_media_replicas",
        lambda *args: events.append("sync"),
    )
    monkeypatch.setattr("linkharbor.worker.time.sleep", lambda *args: None)

    run_worker(settings, max_loops=1)

    assert events == ["sync"]
