from app.services import object_storage_service


class FakeResponse:
    def __init__(self):
        self.closed = False
        self.released = False
        self.chunks = [b"\xef\xbb\xbfstore_id,name,title\n", b"S1,Store 1,Title 1\n"]

    def close(self):
        self.closed = True

    def release_conn(self):
        self.released = True

    def stream(self, chunk_size):
        yield from self.chunks


class FakeClient:
    def __init__(self, response):
        self.response = response

    def get_object(self, bucket, object_key):
        return self.response


def test_open_raw_file_text_streams_decoded_lines_and_closes_response(monkeypatch):
    response = FakeResponse()
    monkeypatch.setattr(object_storage_service, "_client", lambda: FakeClient(response))

    with object_storage_service.open_raw_file_text("stores/job/file.csv") as lines:
        assert list(lines) == ["store_id,name,title\n", "S1,Store 1,Title 1\n"]

    assert response.closed is True
    assert response.released is True
