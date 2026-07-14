import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from fastapi.testclient import TestClient

import main as main_module
from main import MAX_CODE_LENGTH, app


@pytest.fixture
def client():
    return TestClient(app)


def test_health_endpoint(client):
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert "status" in body
    assert "docker_available" in body
    assert "max_concurrent_executions" in body


def test_execute_rejects_empty_code(client, monkeypatch):
    monkeypatch.setattr(main_module, "docker_available", True)
    response = client.post("/execute", json={"code": "   "})
    assert response.status_code == 400


def test_execute_rejects_missing_code(client, monkeypatch):
    monkeypatch.setattr(main_module, "docker_available", True)
    response = client.post("/execute", json={})
    assert response.status_code == 422


def test_execute_rejects_code_over_max_length(client, monkeypatch):
    monkeypatch.setattr(main_module, "docker_available", True)
    too_long = "a" * (MAX_CODE_LENGTH + 1)
    response = client.post("/execute", json={"code": too_long})
    assert response.status_code == 422


def test_execute_accepts_code_at_max_length(client, monkeypatch):
    """Confirms the boundary itself isn't accidentally rejected."""
    monkeypatch.setattr(main_module, "docker_available", False)
    exactly_max = "a" * MAX_CODE_LENGTH
    response = client.post("/execute", json={"code": exactly_max})
    # Docker is unavailable in this test, so we expect 503, not a 422 —
    # proving validation passed and it got past the length check.
    assert response.status_code == 503


def test_execute_returns_503_when_docker_unavailable(client, monkeypatch):
    monkeypatch.setattr(main_module, "docker_available", False)
    response = client.post("/execute", json={"code": "print('hi')"})
    assert response.status_code == 503


def test_execute_runs_code_when_docker_available(client, monkeypatch):
    """
    End-to-end test that actually shells out to Docker. Skips automatically
    in environments without Docker access (e.g. most CI runners without
    Docker-in-Docker configured), so it won't fail the build there.
    """
    if not main_module.check_docker():
        pytest.skip("Docker is not available in this environment")

    monkeypatch.setattr(main_module, "docker_available", True)
    response = client.post("/execute", json={"code": "print('hello from sandbox')"})
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert "hello from sandbox" in data["stdout"]
