"""
Tests for the /api/v1/chat endpoint (app/main.py).

run_agent is mocked here — this verifies the FastAPI wiring (request
validation, response shape, status codes) independently of the LLM/agent
internals, which are covered separately in test_agent.py.
"""

from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_check_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_chat_endpoint_returns_agent_result():
    """End-to-end wiring check: FastAPI -> run_agent -> ChatResponse."""
    fake_result = {
        "reply": "Here are flights from Chennai to Paris.",
        "tool_calls": [
            {
                "tool": "search_flights",
                "input": {
                    "origin": "Chennai",
                    "destination": "Paris",
                    "departure_date": "2026-09-01",
                },
                "output": {"offers": []},
            }
        ],
        "error": None,
    }

    with patch("app.main.run_agent", new=AsyncMock(return_value=fake_result)):
        response = client.post(
            "/api/v1/chat",
            json={"message": "Find flights from Chennai to Paris on 2026-09-01."},
        )

    assert response.status_code == 200
    body = response.json()
    assert body["reply"] == fake_result["reply"]
    assert body["tool_calls"][0]["tool"] == "search_flights"
    assert body["error"] is None


def test_chat_endpoint_missing_message_field_is_rejected():
    """Invalid input: `message` is a required field."""
    response = client.post("/api/v1/chat", json={})
    assert response.status_code == 422


def test_chat_endpoint_surfaces_agent_level_error_without_500():
    """When run_agent's own error handling reports a failure (LLM/API
    outage etc.), the endpoint still returns 200 with a safe reply plus the
    error field — run_agent's contract is to never raise, so main.py never
    needs its own try/except here."""
    fake_result = {
        "reply": "Sorry, something went wrong while planning your trip. Please try again.",
        "tool_calls": [],
        "error": "OpenRouter unreachable",
    }

    with patch("app.main.run_agent", new=AsyncMock(return_value=fake_result)):
        response = client.post("/api/v1/chat", json={"message": "Plan a trip to Tokyo."})

    assert response.status_code == 200
    assert response.json()["error"] == "OpenRouter unreachable"
