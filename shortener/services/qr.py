import io

import segno
from reportlab.graphics import renderPDF
from reportlab.pdfgen import canvas
from svglib.svglib import svg2rlg


def _make_svg_bytes(text: str) -> bytes:
    qr = segno.make(text)
    buffer = io.BytesIO()
    qr.save(buffer, kind="svg")
    return buffer.getvalue()


def build_qr_svg(text: str) -> bytes:
    return _make_svg_bytes(text)


def build_qr_pdf(text: str) -> bytes:
    svg_bytes = _make_svg_bytes(text)
    svg_buffer = io.BytesIO(svg_bytes)
    drawing = svg2rlg(svg_buffer)
    if drawing is None:
        return b""
    pdf_buffer = io.BytesIO()
    pdf_canvas = canvas.Canvas(pdf_buffer)
    renderPDF.draw(drawing, pdf_canvas, 0, 0)
    pdf_canvas.save()
    return pdf_buffer.getvalue()
