
import copy

import pytest
from fastapi.testclient import TestClient

from src import main
from src.data_loader import load_all_data


@pytest.fixture
def client(monkeypatch, tmp_path):
    """Create an isolated API client for each test."""
    monkeypatch.setattr(
        main, "DATA", copy.deepcopy(load_all_data())
    )

    # Keep test actions separate from the real project action log.
    monkeypatch.setattr(
        main,
        "ACTION_LOG_PATH",
        tmp_path / "actions_log.jsonl",
    )

    return TestClient(main.app)


def test_health_endpoint(client):
    response = client.get("/health")

    assert response.status_code == 200


def test_get_tools_returns_eight_tools(client):
    response = client.get("/tools")

    assert response.status_code == 200

    result = response.json()
    assert "tools" in result
    assert len(result["tools"]) == 8


def test_list_students_endpoint(client):
    response = client.post(
        "/tools/list_students",
        json={
            "caller_id": "P001",
            "role": "parent",
            "args": {},
        },
    )

    assert response.status_code == 200

    result = response.json()
    assert result["ok"] is True
    assert result["data"]["students"][0]["student_id"] == "ST001"


def test_get_roadmap_endpoint(client):
    response = client.post(
        "/tools/get_roadmap",
        json={
            "caller_id": "ST001",
            "role": "teen",
            "args": {"student_id": "ST001"},
        },
    )

    assert response.status_code == 200
    assert response.json()["ok"] is True


def test_unauthorized_access_returns_forbidden(client):
    response = client.post(
        "/tools/get_roadmap",
        json={
            "caller_id": "ST001",
            "role": "teen",
            "args": {"student_id": "ST002"},
        },
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden"


def test_unknown_tool_returns_not_found(client):
    response = client.post(
        "/tools/unknown_tool",
        json={
            "caller_id": "ST001",
            "role": "teen",
            "args": {},
        },
    )

    assert response.status_code == 404
    assert response.json()["ok"] is False


def test_invalid_request_returns_error_envelope(client):
    response = client.post(
        "/tools/get_roadmap",
        json={
            "caller_id": "ST001",
            "role": "teen",
            "args": {},
        },
    )

    assert response.status_code == 400
    assert response.json()["ok"] is False
    assert "error" in response.json()


def test_invalid_role_is_rejected(client):
    response = client.post(
        "/tools/list_students",
        json={
            "caller_id": "ST001",
            "role": "admin",
            "args": {},
        },
    )

    assert response.status_code == 400
    assert response.json()["ok"] is False
