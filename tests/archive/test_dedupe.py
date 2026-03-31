from linkharbor.models import Capture, Entry


def test_normalize_url_strips_tracking_params():
    from linkharbor.archive.normalize import normalize_url

    assert (
        normalize_url("https://example.com/post?utm_source=wx&id=1")
        == "https://example.com/post?id=1"
    )


def test_second_receipt_reuses_existing_entry(session, intake_service):
    first = intake_service.ingest_urls(["https://example.com/post?id=1"])
    second = intake_service.ingest_urls(["https://example.com/post?id=1&utm_source=wechat"])

    assert session.query(Entry).count() == 1
    assert session.query(Capture).count() == 1
    assert first[0].entry_id == second[0].entry_id
