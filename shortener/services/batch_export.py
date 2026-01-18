import io

from django.conf import settings
from django.core.files.base import ContentFile
from django.urls import reverse
from openpyxl import Workbook

from shortener.models import ImportBatch


def build_export_xlsx(batch: ImportBatch) -> ContentFile:
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["source_url", "code", "short_url", "status", "error"])

    rows = (
        batch.rows.select_related("short_link")
        .all()
        .order_by("row_number")
    )
    for row in rows:
        code = row.short_link.code if row.short_link else ""
        if code:
            path = reverse("redirect", kwargs={"code": code})
            base_url = settings.PUBLIC_BASE_URL
            short_url = f"{base_url}{path}" if base_url else path
        else:
            short_url = ""
        sheet.append(
            [
                row.source_url,
                code,
                short_url,
                row.status,
                row.error,
            ]
        )

    buffer = io.BytesIO()
    workbook.save(buffer)
    return ContentFile(buffer.getvalue())
