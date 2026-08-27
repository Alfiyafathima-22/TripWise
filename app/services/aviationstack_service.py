"""
Aviationstack API service.

Handles:
- Worldwide flight data search
- Dynamic origin/destination IATA code resolution
- Async HTTP requests using httpx

No cities, airports, flight numbers, or prices are hardcoded.
"""

from typing import Any, Optional

import httpx

from app.core.config import get_settings

settings = get_settings()


class AviationstackAPIError(Exception):
    """Raised when the Aviationstack API returns an error."""


class AviationstackService:
    """Thin async client around the Aviationstack API."""

    def __init__(self) -> None:
        self._base_url = settings.AVIATIONSTACK_BASE_URL.rstrip("/")
        self._api_key = settings.AVIATIONSTACK_API_KEY

    async def _request(
        self,
        endpoint: str,
        params: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """Make an authenticated request to Aviationstack."""

        request_params = params or {}
        request_params["access_key"] = self._api_key

        url = f"{self._base_url}/{endpoint.lstrip('/')}"

        async with httpx.AsyncClient(timeout=30.0) as client:
            try:
                response = await client.get(
                    url,
                    params=request_params,
                )
                response.raise_for_status()

            except httpx.HTTPStatusError as exc:
                raise AviationstackAPIError(
                    f"Aviationstack API error: "
                    f"{exc.response.status_code} - "
                    f"{exc.response.text}"
                ) from exc

            except httpx.RequestError as exc:
                raise AviationstackAPIError(
                    f"Aviationstack request error: {exc}"
                ) from exc

        payload = response.json()

        if payload.get("error"):
            error = payload["error"]

            if isinstance(error, dict):
                message = error.get("message", "Unknown Aviationstack error")
            else:
                message = str(error)

            raise AviationstackAPIError(message)

        return payload

    async def search_flights(
        self,
        origin: str,
        destination: str,
        flight_date: str,
        max_results: int = 5,
    ) -> dict[str, Any]:
        """
        Search worldwide flight data.

        Origin and destination can be IATA airport codes.
        """

        params: dict[str, Any] = {
            "flight_date": flight_date,
            "dep_iata": origin.upper(),
            "arr_iata": destination.upper(),
            "limit": max_results,
        }

        return await self._request(
            "/flights",
            params=params,
        )


_aviationstack_service: Optional[AviationstackService] = None


def get_aviationstack_service() -> AviationstackService:
    """Return a singleton AviationstackService instance."""

    global _aviationstack_service

    if _aviationstack_service is None:
        _aviationstack_service = AviationstackService()

    return _aviationstack_service