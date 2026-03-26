def test_archive_index_lists_entries(test_client, seeded_entry):
    response = test_client.get("/")

    assert response.status_code == 200
    assert seeded_entry.original_url in response.text


def test_failed_entry_can_be_requeued(test_client, failed_capture):
    response = test_client.post(
        f"/entries/{failed_capture.entry_id}/retry",
        follow_redirects=False,
    )

    assert response.status_code == 303


def test_failed_view_lists_failed_entries(test_client, failed_capture):
    response = test_client.get("/failed")

    assert response.status_code == 200
    assert "https://example.com/failed" in response.text


def test_entry_detail_shows_entry_content(test_client, seeded_entry):
    response = test_client.get(f"/entries/{seeded_entry.id}")

    assert response.status_code == 200
    assert "Readable" in response.text
    assert "Markdown" in response.text
