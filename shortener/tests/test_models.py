import pytest
from django.db import IntegrityError, transaction

from shortener.models import ShortLink


@pytest.mark.django_db
def test_shortlink_code_required_and_unique():
    short_link = ShortLink.objects.create(
        code="abc123",
        target_url="https://example.com",
    )
    assert short_link.code == "abc123"

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            ShortLink.objects.create(target_url="https://example.org")

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            ShortLink.objects.create(code="abc123", target_url="https://example.net")


@pytest.mark.django_db
def test_shortlink_payload_default():
    short_link = ShortLink.objects.create(
        code="payload",
        target_url="https://example.com",
    )
    assert short_link.payload == {}
