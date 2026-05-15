from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.api.v1 import imports
from app.services.file_service import SavedFile


def test_upload_persists_and_enqueues_only_after_minio_upload(monkeypatch):
    calls = []

    def fake_save_upload_file(file, generated_job_id, file_type):
        calls.append("upload_file")
        return SavedFile("stores.csv", f"stores/{generated_job_id}/stores.csv", "hash")

    def fake_create_job(db, file_type, filename, object_key, file_hash, job_id):
        calls.append("create_job")
        return SimpleNamespace(id=job_id)

    def fake_mark_queued(db, queued_job_id):
        calls.append("mark_queued")

    def fake_enqueue(enqueued_job_id, background_tasks):
        calls.append("enqueue")

    monkeypatch.setattr(imports, "save_upload_file", fake_save_upload_file)
    monkeypatch.setattr(imports, "create_job", fake_create_job)
    monkeypatch.setattr(imports, "mark_queued", fake_mark_queued)
    monkeypatch.setattr(imports, "_enqueue", fake_enqueue)

    response = imports._upload("stores", object(), object(), object())

    assert response.file_type == "stores"
    assert response.status == "UPLOADED"
    assert calls == ["upload_file", "create_job", "mark_queued", "enqueue"]


def test_upload_failure_does_not_create_job_or_enqueue(monkeypatch):
    calls = []

    def fake_save_upload_file(file, generated_job_id, file_type):
        calls.append("upload_file")
        raise HTTPException(status_code=503, detail="MinIO upload failed")

    monkeypatch.setattr(imports, "save_upload_file", fake_save_upload_file)
    monkeypatch.setattr(imports, "create_job", lambda *args, **kwargs: calls.append("create_job"))
    monkeypatch.setattr(imports, "mark_queued", lambda *args, **kwargs: calls.append("mark_queued"))
    monkeypatch.setattr(imports, "_enqueue", lambda *args, **kwargs: calls.append("enqueue"))

    with pytest.raises(HTTPException):
        imports._upload("stores", object(), object(), object())

    assert calls == ["upload_file"]
