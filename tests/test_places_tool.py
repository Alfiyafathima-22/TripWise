"""
Tests for app/tools/places_tool.py.

GeoapifyService is mocked — no real network calls to Geoapify are made.
"""

from unittest.mock import AsyncMock, patch

from app.schemas.tool_schemas import PlacesSearchInput
from app.services.geoapify_service import GeoapifyAPIError
from app.tools.places_tool import _search_places, search_places_tool

SAMPLE_GEOAPIFY_RESULT = {
    "resolved_location": {"lat": 48.8566, "lon": 2.3522, "formatted": "Paris, France"},
    "categories_used": "heritage",
    "places": [
        {
            "properties": {
                "name": "Eiffel Tower",
                "categories": ["tourism.sights"],
                "formatted": "Champ de Mars, Paris",
                "lat": 48.8584,
                "lon": 2.2945,
            }
        }
    ],
}


async def test_search_places_simplifies_results():
    mock_service = AsyncMock()
    mock_service.search_places.return_value = SAMPLE_GEOAPIFY_RESULT

    with patch("app.tools.places_tool.get_geoapify_service", return_value=mock_service):
        result = await _search_places(
            destination="Paris, France", preferences=["historical places"]
        )

    assert result["resolved_location"]["formatted"] == "Paris, France"
    assert result["places"][0]["name"] == "Eiffel Tower"


async def test_search_places_no_results():
    mock_service = AsyncMock()
    mock_service.search_places.return_value = {"resolved_location": None, "places": []}

    with patch("app.tools.places_tool.get_geoapify_service", return_value=mock_service):
        result = await _search_places(destination="Nowhereville")

    assert result["places"] == []
    assert "message" in result


async def test_search_places_api_failure_returns_error_dict_not_raise():
    """API failure: geocode/search failure must not propagate an exception."""
    mock_service = AsyncMock()
    mock_service.search_places.side_effect = GeoapifyAPIError("geocode failed")

    with patch("app.tools.places_tool.get_geoapify_service", return_value=mock_service):
        result = await _search_places(destination="???")

    assert "error" in result


def test_places_schema_defaults():
    schema = PlacesSearchInput(destination="Tokyo")
    assert schema.radius_meters == 10000
    assert schema.limit == 10
    assert schema.preferences is None


def test_search_places_tool_wired_to_correct_schema():
    assert search_places_tool.name == "search_places"
    assert search_places_tool.args_schema.__name__ == "PlacesSearchInput"
