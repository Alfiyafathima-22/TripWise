"""
LangChain tool: search_places

Wraps GeoapifyService.search_places so the LLM agent can call it with
dynamically decided arguments. No destinations or place lists are
hardcoded — everything is resolved live from the Geoapify API.
"""

from langchain_core.tools import StructuredTool

from app.schemas.tool_schemas import PlacesSearchInput
from app.services.geoapify_service import GeoapifyAPIError, get_geoapify_service


async def _search_places(
    destination: str,
    preferences: list[str] | None = None,
    radius_meters: int = 10000,
    limit: int = 10,
) -> dict:
    """Async implementation backing the search_places tool."""
    service = get_geoapify_service()
    try:
        result = await service.search_places(
            destination=destination,
            preferences=preferences,
            radius_meters=radius_meters,
            limit=limit,
        )
    except GeoapifyAPIError as exc:
        return {"error": str(exc)}

    places = result.get("places", [])
    if not places:
        return {
            "message": "No places found for the given destination/preferences.",
            "places": [],
        }

    simplified_places = []
    for feature in places:
        props = feature.get("properties", {})
        simplified_places.append(
            {
                "name": props.get("name") or props.get("address_line1"),
                "categories": props.get("categories", []),
                "address": props.get("formatted"),
                "lat": props.get("lat"),
                "lon": props.get("lon"),
            }
        )

    return {
        "resolved_location": result.get("resolved_location"),
        "places": simplified_places,
    }


search_places_tool = StructuredTool.from_function(
    coroutine=_search_places,
    name="search_places",
    description=(
        "Search for real attractions/places of interest near a "
        "destination, optionally filtered by the user's stated "
        "preferences (e.g. museums, historical places, nature, beaches). "
        "Use this when the user asks what to see/do at a destination, or "
        "wants a places/attractions recommendation as part of trip planning."
    ),
    args_schema=PlacesSearchInput,
)
