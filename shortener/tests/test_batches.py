import io
import json
import zipfile

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from openpyxl import Workbook
from rest_framework.test import APIClient

from shortener.models import ImportBatch, ImportRow, LinkTemplate, ShortLink


def _make_xlsx(headers, rows) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    if headers:
        sheet.append(headers)
    for row in rows:
        sheet.append(row)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


@pytest.mark.django_db
def test_batch_upload_api(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    content = _make_xlsx(["url"], [["https://example.com"]])
    upload = SimpleUploadedFile(
        "import.xlsx",
        content,
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )

    client = APIClient()
    response = client.post("/api/batches/", {"file": upload}, format="multipart")

    assert response.status_code == 201
    data = response.json()
    assert "id" in data
    assert data["status"] == ImportBatch.Status.QUEUED
    assert data["status_url"]
    assert data["export_url"]
    assert data["qrs_url"]
    assert data["id"] in data["status_url"]
    assert data["id"] in data["export_url"]
    assert data["id"] in data["qrs_url"]

    batch = ImportBatch.objects.first()
    assert batch is not None
    assert batch.status == ImportBatch.Status.QUEUED
    assert batch.file


@pytest.mark.django_db
def test_batch_list_api_empty():
    client = APIClient()
    response = client.get("/api/batches/")

    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)


@pytest.mark.django_db
def test_batch_status_api_urls_and_ready():
    batch = ImportBatch.objects.create()
    client = APIClient()
    response = client.get(f"/api/batches/{batch.id}/")

    assert response.status_code == 200
    data = response.json()
    assert "export_url" in data
    assert "qrs_url" in data
    assert "is_ready" in data
    assert data["is_ready"] is False


@pytest.mark.django_db
def test_process_batches_command(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    payload = {"utm": "test"}
    content = _make_xlsx(
        ["url", "payload"],
        [
            ["https://example.com", json.dumps(payload)],
            ["https://example.org", ""],
        ],
    )
    upload = SimpleUploadedFile(
        "import.xlsx",
        content,
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    batch = ImportBatch.objects.create(file=upload)

    call_command("process_batches", once=True)

    batch.refresh_from_db()
    assert batch.status == ImportBatch.Status.DONE
    assert batch.total_rows == 2
    assert batch.processed_rows == 2
    assert batch.success_rows == 2
    assert batch.failed_rows == 0
    assert ImportRow.objects.filter(batch=batch).count() == 2
    assert ShortLink.objects.count() == 2
    first_row = ImportRow.objects.filter(batch=batch).order_by("row_number").first()
    assert first_row is not None
    assert first_row.payload == payload
    assert first_row.short_link is not None
    assert batch.export_file
    assert batch.qr_zip_file

    with batch.export_file.open("rb") as export_fp:
        export_data = export_fp.read()
    assert export_data

    with batch.qr_zip_file.open("rb") as qr_fp:
        qr_data = qr_fp.read()
    assert qr_data

    with zipfile.ZipFile(io.BytesIO(qr_data)) as archive:
        names = archive.namelist()
    assert any(name.endswith(".svg") for name in names)
    assert any(name.endswith(".pdf") for name in names)


@pytest.mark.django_db
def test_process_next_batch_service(settings, tmp_path):
    from shortener.services.batch_processor import process_next_batch

    settings.MEDIA_ROOT = tmp_path
    content = _make_xlsx(["url"], [["https://example.com"]])
    upload = SimpleUploadedFile(
        "import.xlsx",
        content,
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    batch = ImportBatch.objects.create(file=upload)

    assert process_next_batch() is True

    batch.refresh_from_db()
    assert batch.status == ImportBatch.Status.DONE
    assert ImportRow.objects.filter(batch=batch).count() == 1
    assert ShortLink.objects.count() == 1


@pytest.mark.django_db
def test_batch_import_uses_template(settings, tmp_path):
    from shortener.services.batch_processor import process_next_batch

    settings.MEDIA_ROOT = tmp_path
    template = LinkTemplate.objects.create(
        name="client",
        pattern="{client_id}-{rand:4}",
    )
    payload = {"client_id": "777"}
    content = _make_xlsx(
        ["url", "payload"],
        [["https://example.com", json.dumps(payload)]],
    )
    upload = SimpleUploadedFile(
        "import.xlsx",
        content,
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )

    client = APIClient()
    response = client.post(
        "/api/batches/",
        {
            "file": upload,
            "template_name": template.name,
        },
        format="multipart",
    )
    assert response.status_code == 201

    assert process_next_batch() is True

    short_link = ShortLink.objects.first()
    assert short_link is not None
    assert short_link.code.startswith("777-")


def test_app_ready_skips_worker_in_pytest(monkeypatch):
    import shortener
    from shortener.apps import ShortenerConfig

    monkeypatch.setenv("BATCH_WORKER_ENABLED", "true")
    monkeypatch.setenv("PYTEST_CURRENT_TEST", "1")
    monkeypatch.setattr("sys.argv", ["manage.py", "runserver"])

    started = {"value": False}

    def _fake_start(self):
        started["value"] = True

    monkeypatch.setattr("threading.Thread.start", _fake_start)

    app = ShortenerConfig("shortener", shortener)
    app.ready()

    assert started["value"] is False
