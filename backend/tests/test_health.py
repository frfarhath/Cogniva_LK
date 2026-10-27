# backend/tests/test_health.py
"""Health endpoints, request IDs and the error envelope."""

import re
import shutil

from tests.conftest import FakeSession


def test_live(client):
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ready_ok(client):
    response = client.get("/health/ready")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "checks": {"database": "ok", "storage": "ok"},
    }


def test_ready_reports_database_failure_without_leaking_details(client):
    from app.api.dependencies import get_db_session

    client.app.dependency_overrides[get_db_session] = lambda: FakeSession(fail=True)
    response = client.get("/health/ready")
    assert response.status_code == 503
    assert response.json()["checks"]["database"] == "failed"
    assert "secret-host-details" not in response.text


def test_ready_reports_storage_failure(client, settings):
    shutil.rmtree(settings.storage_dir)
    response = client.get("/health/ready")
    assert response.status_code == 503
    assert response.json()["checks"]["storage"] == "failed"


def test_request_id_generated(client):
    response = client.get("/health/live")
    assert re.fullmatch(r"[0-9a-f]{32}", response.headers["X-Request-ID"])


def test_valid_request_id_is_echoed(client):
    response = client.get("/health/live", headers={"X-Request-ID": "abc12345-test"})
    assert response.headers["X-Request-ID"] == "abc12345-test"


def test_invalid_request_id_is_replaced(client):
    response = client.get("/health/live", headers={"X-Request-ID": "bad id!!\n"})
    assert re.fullmatch(r"[0-9a-f]{32}", response.headers["X-Request-ID"])


def test_unknown_route_uses_error_envelope(client):
    response = client.get("/does-not-exist")
    assert response.status_code == 404
    error = response.json()["error"]
    assert error["code"] == "not_found"
    assert error["request_id"] == response.headers["X-Request-ID"]