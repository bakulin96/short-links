import io
import zipfile

from django.core.files.base import ContentFile
from django.urls import reverse

from shortener.models import ImportBatch
from shortener.services.qr import build_qr_pdf, build_qr_svg


def build_qr_zip(batch: ImportBatch) -> ContentFile:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        rows = (
            batch.rows.select_related("short_link")
            .all()
            .order_by("row_number")
        )
        for row in rows:
            if row.short_link is None:
                continue
            code = row.short_link.code
            short_url = reverse("redirect", kwargs={"code": code})
            svg_bytes = build_qr_svg(short_url)
            pdf_bytes = build_qr_pdf(short_url)
            archive.writestr(f"{code}.svg", svg_bytes)
            archive.writestr(f"{code}.pdf", pdf_bytes)
    return ContentFile(buffer.getvalue())
