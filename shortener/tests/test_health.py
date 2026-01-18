import pytest
from django.urls import reverse

@pytest.mark.django_db
def test_health(client):
    # если у тебя нет name у урла, можно просто client.get("/api/health/")
    resp = client.get("/api/health/")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}
