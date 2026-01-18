import io

from django.conf import settings
from django.http import FileResponse, Http404, HttpResponseRedirect
from django.urls import reverse
from rest_framework import generics
from rest_framework.decorators import api_view
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response

from shortener.models import ClickEvent, ImportBatch, ShortLink
from shortener.serializers import (
    ImportBatchCreateSerializer,
    ImportBatchListSerializer,
    ImportBatchStatusSerializer,
    ShortLinkCreateSerializer,
    ShortLinkReadSerializer,
)
from shortener.services.qr import build_qr_pdf, build_qr_svg


@api_view(["GET"])
def health(_request):
    return Response({"status": "ok"})


@api_view(["GET", "POST"])
def links(request):
    if request.method == "GET":
        queryset = ShortLink.objects.order_by("-created_at")
        serializer = ShortLinkReadSerializer(
            queryset,
            many=True,
            context={"request": request},
        )
        return Response(serializer.data)

    serializer = ShortLinkCreateSerializer(
        data=request.data,
        context={"request": request},
    )
    serializer.is_valid(raise_exception=True)
    short_link = serializer.save()
    output = ShortLinkReadSerializer(short_link, context={"request": request})
    return Response(output.data, status=201)


@api_view(["GET"])
def link_stats(_request, link_id):
    short_link = ShortLink.objects.filter(id=link_id).first()
    if short_link is None:
        raise Http404
    return Response({"id": str(short_link.id), "clicks": short_link.clicks.count()})


def _get_client_ip(meta: dict) -> str | None:
    forwarded_for = meta.get("HTTP_X_FORWARDED_FOR", "")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip() or None
    return meta.get("REMOTE_ADDR")


@api_view(["GET"])
def redirect_by_code(request, code: str):
    short_link = ShortLink.objects.filter(code=code).first()
    if short_link is None or not short_link.is_active:
        raise Http404

    ClickEvent.objects.create(
        short_link=short_link,
        ip=_get_client_ip(request.META),
        user_agent=request.META.get("HTTP_USER_AGENT"),
    )
    return HttpResponseRedirect(short_link.target_url)


@api_view(["GET"])
def link_qr_svg(request, link_id):
    short_link = ShortLink.objects.filter(id=link_id).first()
    if short_link is None:
        raise Http404
    short_url = _get_full_short_url(short_link, request)
    svg_bytes = build_qr_svg(short_url)
    return FileResponse(
        io.BytesIO(svg_bytes),
        content_type="image/svg+xml",
        as_attachment=True,
        filename=f"{short_link.code}.svg",
    )


@api_view(["GET"])
def link_qr_pdf(request, link_id):
    short_link = ShortLink.objects.filter(id=link_id).first()
    if short_link is None:
        raise Http404
    short_url = _get_full_short_url(short_link, request)
    pdf_bytes = build_qr_pdf(short_url)
    return FileResponse(
        io.BytesIO(pdf_bytes),
        content_type="application/pdf",
        as_attachment=True,
        filename=f"{short_link.code}.pdf",
    )


class BatchListCreateView(generics.ListCreateAPIView):
    parser_classes = [MultiPartParser, FormParser]

    def get_queryset(self):
        return ImportBatch.objects.order_by("-created_at")

    def get_serializer_class(self):
        if self.request.method == "GET":
            return ImportBatchListSerializer
        return ImportBatchCreateSerializer


@api_view(["GET"])
def batch_status(_request, batch_id):
    batch = ImportBatch.objects.filter(id=batch_id).first()
    if batch is None:
        raise Http404
    serializer = ImportBatchStatusSerializer(batch, context={"request": _request})
    return Response(serializer.data)


@api_view(["GET"])
def batch_export(_request, batch_id):
    batch = ImportBatch.objects.filter(id=batch_id).first()
    if batch is None or not batch.export_file:
        raise Http404
    return FileResponse(
        batch.export_file.open("rb"),
        as_attachment=True,
        filename="export.xlsx",
    )


@api_view(["GET"])
def batch_qrs(_request, batch_id):
    batch = ImportBatch.objects.filter(id=batch_id).first()
    if batch is None or not batch.qr_zip_file:
        raise Http404
    return FileResponse(
        batch.qr_zip_file.open("rb"),
        as_attachment=True,
        filename="qrs.zip",
    )


def _get_full_short_url(short_link: ShortLink, request) -> str:
    path = reverse("redirect", kwargs={"code": short_link.code})
    if settings.PUBLIC_BASE_URL:
        return f"{settings.PUBLIC_BASE_URL}{path}"
    return request.build_absolute_uri(path)
