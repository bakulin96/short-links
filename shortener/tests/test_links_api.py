import pytest
from django.conf import settings
from rest_framework.test import APIClient

from shortener.models import ClickEvent, ShortLink


@pytest.mark.django_db
def test_create_link_api():
    client = APIClient()
    response = client.post(
        "/api/links/",
        {"target_url": "https://example.com"},
        format="json",
    )
    assert response.status_code == 201
    data = response.json()
    assert data["code"]
    assert data["target_url"] == "https://example.com"
    assert data["short_url"].endswith(f"/{data['code']}/")
    assert "/r/" not in data["short_url"]
    assert data["short_url"].startswith("http://testserver")
    assert data["qr_svg_url"].startswith("http://testserver")
    assert data["qr_pdf_url"].startswith("http://testserver")


@pytest.mark.django_db
def test_short_url_uses_public_base_url_without_request(settings):
    settings.PUBLIC_BASE_URL = "https://short.test"
    short_link = ShortLink.objects.create(
        code="abs123",
        target_url="https://example.com",
    )
    from shortener.serializers import ShortLinkReadSerializer

    data = ShortLinkReadSerializer(short_link).data
    assert data["short_url"].startswith(settings.PUBLIC_BASE_URL)


@pytest.mark.django_db
def test_redirect_creates_click():
    short_link = ShortLink.objects.create(
        code="redir1",
        target_url="https://example.com",
    )
    client = APIClient()
    response = client.get(f"/{short_link.code}/")
    assert response.status_code == 302
    assert ClickEvent.objects.filter(short_link=short_link).count() == 1


@pytest.mark.django_db
def test_legacy_redirect_still_works():
    short_link = ShortLink.objects.create(
        code="legacy1",
        target_url="https://example.com",
    )
    client = APIClient()
    response = client.get(f"/r/{short_link.code}/")
    assert response.status_code == 302


@pytest.mark.django_db
def test_stats_endpoint():
    short_link = ShortLink.objects.create(
        code="stats1",
        target_url="https://example.com",
    )
    ClickEvent.objects.create(short_link=short_link)
    ClickEvent.objects.create(short_link=short_link)

    client = APIClient()
    response = client.get(f"/api/links/{short_link.id}/stats/")
    assert response.status_code == 200
    assert response.json()["clicks"] == 2


@pytest.mark.django_db
def test_link_qr_endpoints():
    short_link = ShortLink.objects.create(
        code="qr1234",
        target_url="https://example.com",
    )
    client = APIClient()

    svg_response = client.get(f"/api/links/{short_link.id}/qr.svg")
    assert svg_response.status_code == 200
    assert svg_response["Content-Type"].startswith("image/svg+xml")
    svg_body = b"".join(svg_response.streaming_content)
    assert svg_body

    pdf_response = client.get(f"/api/links/{short_link.id}/qr.pdf")
    assert pdf_response.status_code == 200
    assert pdf_response["Content-Type"].startswith("application/pdf")
    pdf_body = b"".join(pdf_response.streaming_content)
    assert pdf_body
