from django.urls import path

from .views import (
    BatchListCreateView,
    batch_export,
    batch_qrs,
    batch_status,
    health,
    link_qr_pdf,
    link_qr_svg,
    link_stats,
    links,
)

app_name = "shortener"

urlpatterns = [
    path("health/", health, name="health"),
    path("links/", links, name="links"),
    path("links/<uuid:link_id>/stats/", link_stats, name="link-stats"),
    path("links/<uuid:link_id>/qr.svg", link_qr_svg, name="link-qr-svg"),
    path("links/<uuid:link_id>/qr.pdf", link_qr_pdf, name="link-qr-pdf"),
    path("batches/", BatchListCreateView.as_view(), name="batch-create"),
    path("batches/<uuid:batch_id>/", batch_status, name="batch-status"),
    path("batches/<uuid:batch_id>/export/", batch_export, name="batch-export"),
    path("batches/<uuid:batch_id>/qrs/", batch_qrs, name="batch-qrs"),
]
