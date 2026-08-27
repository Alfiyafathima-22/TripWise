"""
Amadeus API service.

Handles:
- OAuth2 client-credentials token retrieval + caching
- Dynamic city/keyword -> IATA airport code resolution (no hardcoded cities)
- Flight offer search

All calls are async (httpx.AsyncClient). No prices, cities, or airport
codes are hardcoded anywhere in this file.
"""

import time
from typing import Any, Optional

import httpx

from app.core.config import get_settings

settings = get_settings()


class AmadeusAPIError(Exception):
    """Raised when the Amadeus API returns an error or unexpected response."""


class AmadeusService:
    """Thin async client around the Amadeus Self-Service Travel APIs."""

    def __init__(self) -> None:
        self._base_url = settings.AMADEUS_BASE_URL.rstrip("/")
        self._client_id = settings.AMADEUS_CLIENT_ID
        self._client_secret = settings.AMADEUS_CLIENT_SECRET

        # In-memory token cache: {"token": str, "expires_at": float}
        self._token_cache: dict[str, Any] = {}

    async def _get_access_token(self) -> str:
        """
        Returns a valid OAuth2 access token, fetching a new one if the
        cached token is missing or expired. Amadeus test tokens are
        typically valid for ~30 minutes.
        """
        now = time.time()
        cached_token = self._token_cache.get("token")
        expires_at = self._token_cache.get("expires_at", 0)

        if cached_token and now < expires_at:
            return cached_token

        url = f"{self._base_url}/v1/security/oauth2/token"
        data = {
            "grant_type": "client_credentials",
            "client_id": self._client_id,
            "client_secret": self._client_secret,
        }

        async with httpx.AsyncClient(timeout=20.0) as client:
            try:
                response = await client.post(url, data=data)
                response.raise_for_status()
            except httpx.HTTPStatusError as exc:
                raise AmadeusAPIError(
                    f"Amadeus auth failed: {exc.response.status_code} "
                    f"{exc.response.text}"
                ) from exc
            except httpx.RequestError as exc:
                raise AmadeusAPIError(f"Amadeus auth request error: {exc}") from exc

        payload = response.json()
        token = payload.get("access_token")
        expires_in = payload.get("expires_in", 1800)

        if not token:
            raise AmadeusAPIError("Amadeus auth response missing access_token.")

        # Cache with a small safety margin (30s) before actual expiry.
        self._token_cache = {
            "token": token,
            "expires_at": now + max(expires_in - 30, 0),
        }
        return token

    async def _request(
        self, method: str, path: str, params: Optional[dict] = None
    ) -> dict:
        """Authenticated request helper against the Amadeus API."""
        token = await self._get_access_token()
        url = f"{self._base_url}{path}"
        headers = {"Authorization": f"Bearer {token}"}

        async with httpx.AsyncClient(timeout=30.0) as client:
            try:
                response = await client.request(
                    method, url, headers=headers, params=params
                )
                response.raise_for_status()
            except httpx.HTTPStatusError as exc:
                raise AmadeusAPIError(
                    f"Amadeus API error ({path}): {exc.response.status_code} "
                    f"{exc.response.text}"
                ) from exc
            except httpx.RequestError as exc:
                raise AmadeusAPIError(
                    f"Amadeus API request error ({path}): {exc}"
                ) from exc

        return response.json()

    async def resolve_iata_code(self, keyword: str) -> Optional[str]:
        """
        Dynamically resolves a free-text city/airport name (e.g. "Chennai",
        "Paris") to an IATA code (e.g. "MAA", "CDG"/"PAR") using Amadeus's
        Airport & City Search API. Returns None if nothing is found.
        """
        params = {
            "subType": "CITY,AIRPORT",
            "keyword": keyword,
            "page[limit]": 1,
        }
        payload = await self._request(
            "GET", "/v1/reference-data/locations", params=params
        )
        data = payload.get("data") or []
        if not data:
            return None
        return data[0].get("iataCode")

    async def search_flights(
        self,
        origin: str,
        destination: str,
        departure_date: str,
        return_date: Optional[str] = None,
        adults: int = 1,
        travel_class: Optional[str] = None,
        max_results: int = 5,
        currency_code: str = "INR",
    ) -> dict:
        """
        Searches real-time flight offers between two locations.

        `origin` and `destination` may be full city names OR IATA codes —
        this method resolves names to codes dynamically before searching.
        """
        origin_code = origin if len(origin) == 3 and origin.isalpha() else None
        if not origin_code:
            origin_code = await self.resolve_iata_code(origin)
        if not origin_code:
            raise AmadeusAPIError(f"Could not resolve IATA code for origin: {origin}")

        dest_code = (
            destination if len(destination) == 3 and destination.isalpha() else None
        )
        if not dest_code:
            dest_code = await self.resolve_iata_code(destination)
        if not dest_code:
            raise AmadeusAPIError(
                f"Could not resolve IATA code for destination: {destination}"
            )

        params: dict[str, Any] = {
            "originLocationCode": origin_code,
            "destinationLocationCode": dest_code,
            "departureDate": departure_date,
            "adults": adults,
            "currencyCode": currency_code,
            "max": max_results,
        }
        if return_date:
            params["returnDate"] = return_date
        if travel_class:
            params["travelClass"] = travel_class

        payload = await self._request(
            "GET", "/v2/shopping/flight-offers", params=params
        )
        return payload


_amadeus_service: Optional[AmadeusService] = None


def get_amadeus_service() -> AmadeusService:
    """Returns a singleton AmadeusService instance."""
    global _amadeus_service
    if _amadeus_service is None:
        _amadeus_service = AmadeusService()
    return _amadeus_service
