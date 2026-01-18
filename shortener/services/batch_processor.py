import json
import logging
import os
import time

from django.db import transaction
from django.utils import timezone
from openpyxl import load_workbook

from shortener.models import ImportBatch, ImportRow
from shortener.services.batch_export import build_export_xlsx
from shortener.services.batch_qr_zip import build_qr_zip
from shortener.services.shortlinks import CodeGenerationError, create_short_link

HEADER_KEYS = {"url", "source_url", "payload"}


def process_next_batch() -> bool:
    batch = _claim_next_batch()
    if batch is None:
        return False
    _process_batch(batch)
    return True


def worker_loop(poll_seconds: int | None = None) -> None:
    if poll_seconds is None:
        poll_seconds = _get_poll_seconds()

    while True:
        try:
            processed = process_next_batch()
        except Exception:
            logging.getLogger(__name__).exception("Batch worker failed")
            processed = False

        if not processed:
            time.sleep(poll_seconds)


def _claim_next_batch() -> ImportBatch | None:
    with transaction.atomic():
        batch = (
            ImportBatch.objects.select_for_update(skip_locked=True)
            .filter(status=ImportBatch.Status.QUEUED)
            .order_by("created_at")
            .first()
        )
        if batch is None:
            return None
        batch.status = ImportBatch.Status.PROCESSING
        batch.started_at = timezone.now()
        batch.error = ""
        batch.save(update_fields=["status", "started_at", "error"])
        return batch


def _process_batch(batch: ImportBatch) -> None:
    workbook = None
    try:
        workbook = load_workbook(batch.file.path, read_only=True)
        sheet = workbook.active
        rows = sheet.iter_rows(values_only=True)
        first_row = next(rows, None)

        if first_row is None:
            batch.total_rows = 0
            batch.processed_rows = 0
            batch.success_rows = 0
            batch.failed_rows = 0
            batch.status = ImportBatch.Status.DONE
            batch.finished_at = timezone.now()
            batch.save(
                update_fields=[
                    "total_rows",
                    "processed_rows",
                    "success_rows",
                    "failed_rows",
                    "status",
                    "finished_at",
                ]
            )
            return

        header_map, has_header = _parse_header(first_row)
        total_rows = sheet.max_row or 0
        if has_header and total_rows > 0:
            total_rows -= 1
        batch.total_rows = max(total_rows, 0)
        batch.save(update_fields=["total_rows"])

        processed = batch.processed_rows
        success = batch.success_rows
        failed = batch.failed_rows

        def handle_row(row_number: int, values: tuple) -> None:
            nonlocal processed, success, failed
            source_url = _get_value(values, header_map, "url")
            payload_value = _get_value(values, header_map, "payload")
            row_payload = _parse_payload(payload_value)
            default_payload = batch.default_payload or {}
            payload = {**default_payload, **row_payload}

            if not source_url:
                ImportRow.objects.create(
                    batch=batch,
                    row_number=row_number,
                    source_url="",
                    payload=payload,
                    status=ImportRow.Status.FAILED,
                    error="Missing URL",
                )
                processed += 1
                failed += 1
                return

            try:
                short_link = create_short_link(
                    target_url=str(source_url),
                    payload=payload,
                    template=batch.template,
                )
                ImportRow.objects.create(
                    batch=batch,
                    row_number=row_number,
                    source_url=str(source_url),
                    payload=payload,
                    status=ImportRow.Status.DONE,
                    short_link=short_link,
                )
                processed += 1
                success += 1
            except (CodeGenerationError, ValueError) as exc:
                ImportRow.objects.create(
                    batch=batch,
                    row_number=row_number,
                    source_url=str(source_url),
                    payload=payload,
                    status=ImportRow.Status.FAILED,
                    error=str(exc),
                )
                processed += 1
                failed += 1

        start_row_number = 1
        if has_header:
            start_row_number = 2
        else:
            handle_row(1, first_row)

        for idx, values in enumerate(rows, start=start_row_number):
            handle_row(idx, values)
            if processed % 50 == 0:
                batch.processed_rows = processed
                batch.success_rows = success
                batch.failed_rows = failed
                batch.save(
                    update_fields=[
                        "processed_rows",
                        "success_rows",
                        "failed_rows",
                    ]
                )

        batch.processed_rows = processed
        batch.success_rows = success
        batch.failed_rows = failed
        batch.status = ImportBatch.Status.DONE
        batch.finished_at = timezone.now()
        export_content = build_export_xlsx(batch)
        batch.export_file.save(
            f"batch-{batch.id}.xlsx",
            export_content,
            save=False,
        )
        qr_content = build_qr_zip(batch)
        batch.qr_zip_file.save(
            f"batch-{batch.id}.zip",
            qr_content,
            save=False,
        )
        batch.save(
            update_fields=[
                "processed_rows",
                "success_rows",
                "failed_rows",
                "status",
                "finished_at",
                "export_file",
                "qr_zip_file",
            ]
        )
    except Exception as exc:
        batch.status = ImportBatch.Status.FAILED
        batch.error = str(exc)
        batch.finished_at = timezone.now()
        batch.save(update_fields=["status", "error", "finished_at"])
        raise
    finally:
        try:
            if workbook is not None:
                workbook.close()
        except Exception:
            pass


def _parse_header(first_row: tuple) -> tuple[dict[str, int], bool]:
    header_map: dict[str, int] = {}
    has_header = False
    for idx, value in enumerate(first_row):
        if isinstance(value, str):
            key = value.strip().lower()
            if key in HEADER_KEYS:
                header_map[key] = idx
                has_header = True
    if "url" not in header_map and "source_url" not in header_map:
        header_map["url"] = 0
    return header_map, has_header


def _get_value(values: tuple, header_map: dict[str, int], key: str) -> str | None:
    index = header_map.get(key)
    if index is None or index >= len(values):
        return None
    value = values[index]
    if value is None:
        return None
    return str(value).strip()


def _parse_payload(payload_value: str | None) -> dict:
    if not payload_value:
        return {}
    try:
        parsed = json.loads(payload_value)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        return {}
    return {}


def _get_poll_seconds() -> int:
    value = os.getenv("BATCH_WORKER_POLL_SECONDS", "2")
    try:
        seconds = int(value)
    except ValueError:
        return 2
    return max(seconds, 1)
