"""
Geoapify API service.

Handles:
- Dynamic geocoding: destination name -> lat/lon (no hardcoded coordinates)
- Places search around those coordinates, filtered by category

All calls are async (httpx.AsyncClient). No destinations or place data are
hardcoded anywhere in this file.
"""

from typing import Any, Optional

import httpx

from app.core.config import get_settings

settings = get_settings()

# Maps common user-facing preference words to Geoapify place categories.
# This is NOT a hardcoded destination/place list — it's a generic mapping
# from category *concepts* (defined by Geoapify's own taxonomy) to keywords,
# used only to help interpret free-text preferences like "museums" or
# "historical places" into valid Geoapify category filters.
PREFERENCE_CATEGORY_MAP = {
    "museum": "entertainment.museum",
    "museums": "entertainment.museum",
    "history": "heritage",
    "historical": "heritage",
    "historic": "heritage",
    "heritage": "heritage",
    "monument": "heritage",
    "monuments": "heritage",
    "nature": "natural",
    "park": "leisure.park",
    "parks": "leisure.park",
    "beach": "beach",
    "beaches": "beach",
    "shopping": "commercial.shopping_mall",
    "restaurant": "catering.restaurant",
    "restaurants": "catering.restaurant",
    "food": "catering.restaurant",
    "nightlife": "entertainment.nightclub",
    "art": "entertainment.culture",
    "culture": "entertainment.culture",
    "religious": "religion",
    "temple": "religion",
    "temples": "religion",
    "church": "religion",
    "adventure": "sport",
    "sightseeing": "tourism.sights",
    "landmark": "tourism.sights",
    "landmarks": "tourism.sights",
    "attractions": "tourism.attraction",
}

DEFAULT_CATEGORY = "tourism.attraction,tourism.sights"


class GeoapifyAPIError(Exception):
    """Raised when the Geoapify API returns an error or unexpected response."""


class GeoapifyService:
    """Thin async client around the Geoapify Geocoding & Places APIs."""

    def __init__(self) -> None:
        self._base_url = settings.GEOAPIFY_BASE_URL.rstrip("/")
        self._api_key = settings.GEOAPIFY_API_KEY

    async def _get(self, path: str, params: dict) -> dict:
        params = {**params, "apiKey": self._api_key}
        url = f"{self._base_url}{path}"

        async with httpx.AsyncClient(timeout=30.0) as client:
            try:
                response = await client.get(url, params=params)
                response.raise_for_status()
            except httpx.HTTPStatusError as exc:
                raise GeoapifyAPIError(
                    f"Geoapify API error ({path}): {exc.response.status_code} "
                    f"{exc.response.text}"
                ) from exc
            except httpx.RequestError as exc:
                raise GeoapifyAPIError(
                    f"Geoapify API request error ({path}): {exc}"
                ) from exc

        return response.json()

    async def geocode(self, place_name: str) -> Optional[dict]:
        """
        Dynamically resolves a free-text place name (e.g. "Paris, France")
        to latitude/longitude using Geoapify's Geocoding API.
        Returns {"lat": float, "lon": float, "formatted": str} or None.
        """
        params = {"text": place_name, "limit": 1, "format": "json"}
        payload = await self._get("/v1/geocode/search", params=params)
        results = payload.get("results") or []
        if not results:
            return None

        top = results[0]
        return {
            "lat": top.get("lat"),
            "lon": top.get("lon"),
            "formatted": top.get("formatted"),
        }

    @staticmethod
    def _resolve_categories(preferences: Optional[list[str]]) -> str:
        """
        Converts free-text user preferences (e.g. ["museums", "historical
        places"]) into a comma-separated Geoapify category string. Falls
        back to general tourism categories if nothing matches.
        """
        if not preferences:
            return DEFAULT_CATEGORY

        categories: set[str] = set()
        for pref in preferences:
            pref_lower = pref.lower().strip()
            for keyword, category in PREFERENCE_CATEGORY_MAP.items():
                if keyword in pref_lower:
                    categories.add(category)

        if not categories:
            return DEFAULT_CATEGORY

        return ",".join(sorted(categories))

    async def search_places(
        self,
        destination: str,
        preferences: Optional[list[str]] = None,
        radius_meters: int = 10000,
        limit: int = 10,
    ) -> dict:
        """
        Searches attractions/places near a dynamically geocoded destination,
        filtered by category based on user preferences (if provided).
        """
        location = await self.geocode(destination)
        if not location:
            raise GeoapifyAPIError(f"Could not geocode destination: {destination}")

        categories = self._resolve_categories(preferences)

        params: dict[str, Any] = {
            "categories": categories,
            "filter": f"circle:{location['lon']},{location['lat']},{radius_meters}",
            "bias": f"proximity:{location['lon']},{location['lat']}",
            "limit": limit,
        }

        payload = await self._get("/v2/places", params=params)
        return {
            "resolved_location": location,
            "categories_used": categories,
            "places": payload.get("features", []),
        }


_geoapify_service: Optional[GeoapifyService] = None


def get_geoapify_service() -> GeoapifyService:
    """Returns a singleton GeoapifyService instance."""
    global _geoapify_service
    if _geoapify_service is None:
        _geoapify_service = GeoapifyService()
    return _geoapify_service
