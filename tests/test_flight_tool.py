"""
Tests for app/tools/flight_tool.py.

AviationstackService is mocked — no real network calls are made.
"""

from unittest.mock import AsyncMock, patch

import pytest
from pydantic import ValidationError

from app.schemas.tool_schemas import FlightSearchInput
from app.services.aviationstack_service import AviationstackAPIError
from app.tools.flight_tool import _search_flights, search_flights_tool


SAMPLE_AVIATIONSTACK_RESPONSE = {
    "data": [
        {
            "flight_date": "2026-09-01",
            "flight_status": "scheduled",
            "departure": {
                "airport": "Chennai International",
                "iata": "MAA",
                "scheduled": "2026-09-01T10:00:00+00:00",
            },
            "arrival": {
                "airport": "Paris Charles de Gaulle",
                "iata": "CDG",
                "scheduled": "2026-09-01T18:30:00+00:00",
            },
            "airline": {
                "name": "Air France",
                "iata": "AF",
            },
            "flight": {
                "number": "123",
            },
        }
    ]
}


async def test_search_flights_returns_flight_data():
    """Flight search should return Aviationstack flight data."""

    mock_service = AsyncMock()
    mock_service.search_flights.return_value = SAMPLE_AVIATIONSTACK_RESPONSE

    with patch(
        "app.tools.flight_tool.get_aviationstack_service",
        return_value=mock_service,
    ):
        result = await _search_flights(
            origin="MAA",
            destination="CDG",
            departure_date="2026-09-01",
        )

    assert "flights" in result
    assert len(result["flights"]) == 1

    flight = result["flights"][0]

    assert flight["departure"]["iata"] == "MAA"
    assert flight["arrival"]["iata"] == "CDG"
    assert flight["airline"]["iata"] == "AF"
    assert flight["flight_number"] == "123"


async def test_search_flights_no_results():
    """No matching flights should return an empty list."""

    mock_service = AsyncMock()
    mock_service.search_flights.return_value = {"data": []}

    with patch(
        "app.tools.flight_tool.get_aviationstack_service",
        return_value=mock_service,
    ):
        result = await _search_flights(
            origin="MAA",
            destination="CDG",
            departure_date="2026-09-01",
        )

    assert result["flights"] == []
    assert "message" in result


async def test_search_flights_api_failure_returns_error_dict_not_raise():
    """
    API failure should be caught and returned as an error dictionary
    instead of propagating the exception to the agent.
    """

    mock_service = AsyncMock()
    mock_service.search_flights.side_effect = AviationstackAPIError(
        "Aviationstack is down"
    )

    with patch(
        "app.tools.flight_tool.get_aviationstack_service",
        return_value=mock_service,
    ):
        result = await _search_flights(
            origin="MAA",
            destination="CDG",
            departure_date="2026-09-01",
        )

    assert "error" in result
    assert "Aviationstack is down" in result["error"]


def test_flight_schema_rejects_missing_required_fields():
    """Invalid input: destination and departure_date are required."""

    with pytest.raises(ValidationError):
        FlightSearchInput(origin="Chennai")


def test_flight_schema_accepts_minimal_valid_input():
    """Minimal valid flight search input should be accepted."""

    schema = FlightSearchInput(
        origin="Chennai",
        destination="Paris",
        departure_date="2026-09-01",
    )

    assert schema.adults == 1
    assert schema.return_date is None


def test_search_flights_tool_wired_to_correct_schema():
    """LangChain tool should use FlightSearchInput."""

    assert search_flights_tool.name == "search_flights"
    assert search_flights_tool.args_schema.__name__ == "FlightSearchInput"