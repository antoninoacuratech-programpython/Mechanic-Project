import pytest
from django.urls import reverse

from apps.core import health


def test_liveness_is_public_and_ok(api_client):
    response = api_client.get(reverse("core:health-live"))

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readiness_ok_when_all_dependencies_ok(api_client, monkeypatch):
    monkeypatch.setattr(health, "check_database", lambda: "ok")
    monkeypatch.setattr(health, "check_redis", lambda: "ok")

    response = api_client.get(reverse("core:health-ready"))

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "components": {"database": "ok", "redis": "ok"}}


@pytest.mark.parametrize(
    ("database", "redis_status"),
    [("unavailable", "ok"), ("ok", "unavailable"), ("unavailable", "unavailable")],
)
def test_readiness_503_when_a_dependency_fails(api_client, monkeypatch, database, redis_status):
    monkeypatch.setattr(health, "check_database", lambda: database)
    monkeypatch.setattr(health, "check_redis", lambda: redis_status)

    response = api_client.get(reverse("core:health-ready"))

    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "unavailable"
    assert body["components"] == {"database": database, "redis": redis_status}


def test_check_redis_reports_unavailable_without_leaking_errors(settings):
    # Porta 1: garantidamente sem Redis a escutar.
    settings.REDIS_URL = "redis://127.0.0.1:1/0"

    assert health.check_redis() == "unavailable"


@pytest.mark.django_db
def test_check_database_ok_against_real_database():
    """Requer PostgreSQL em execução (docker compose up db)."""
    assert health.check_database() == "ok"


def test_check_redis_not_configured_when_url_empty(settings):
    settings.REDIS_URL = ""

    assert health.check_redis() == "not_configured"


def test_readiness_ok_when_optional_redis_not_configured(api_client, monkeypatch):
    monkeypatch.setattr(health, "check_database", lambda: "ok")
    monkeypatch.setattr(health, "check_redis", lambda: "not_configured")

    response = api_client.get(reverse("core:health-ready"))

    assert response.status_code == 200
    assert response.json()["components"]["redis"] == "not_configured"
