"""
LangChain tool: search_flights

Uses Aviationstack to search worldwide flight data.

No cities, dates, airports, flight numbers, or prices are hardcoded.
All search parameters come dynamically from the user's request through
the LLM tool-calling layer.
"""

from langchain_core.tools import StructuredTool

from app.schemas.tool_schemas import FlightSearchInput
from app.services.aviationstack_service import (
    AviationstackAPIError,
    get_aviationstack_service,
)


async def _search_flights(
    origin: str,
    destination: str,
    departure_date: str,
    return_date: str | None = None,
    adults: int = 1,
    travel_class: str | None = None,
) -> dict:
    """
    Async implementation backing the search_flights tool.

    Aviationstack provides aviation/flight data rather than
    bookable flight offers and fares. Therefore this tool does
    not invent prices.
    """

    service = get_aviationstack_service()

    try:
        result = await service.search_flights(
            origin=origin,
            destination=destination,
            flight_date=departure_date,
            max_results=5,
        )
    except AviationstackAPIError as exc:
        return {"error": str(exc)}

    flights = result.get("data", [])

    if not flights:
        return {
            "message": "No flight data found for the given search criteria.",
            "flights": [],
        }

    simplified_flights = []

    for flight in flights:
        departure = flight.get("departure") or {}
        arrival = flight.get("arrival") or {}
        airline = flight.get("airline") or {}
        flight_info = flight.get("flight") or {}

        simplified_flights.append(
            {
                "flight_number": (
                    flight_info.get("iata")
                    or flight_info.get("number")
                ),
                "airline": {
                    "name": airline.get("name"),
                    "iata": airline.get("iata"),
                },
                "airline_code": airline.get("iata"),
                "status": flight.get("flight_status"),
                "departure": {
                    "airport": departure.get("airport"),
                    "iata": departure.get("iata"),
                    "scheduled": departure.get("scheduled"),
                    "estimated": departure.get("estimated"),
                    "terminal": departure.get("terminal"),
                    "gate": departure.get("gate"),
                },
                "arrival": {
                    "airport": arrival.get("airport"),
                    "iata": arrival.get("iata"),
                    "scheduled": arrival.get("scheduled"),
                    "estimated": arrival.get("estimated"),
                    "terminal": arrival.get("terminal"),
                    "gate": arrival.get("gate"),
                },
            }
        )

    return {
        "origin": origin,
        "destination": destination,
        "departure_date": departure_date,
        "return_date": return_date,
        "passengers": adults,
        "travel_class": travel_class,
        "flights": simplified_flights,
        "note": (
            "Aviationstack provides flight/aviation data. "
            "Flight prices and bookable offers are not included unless "
            "provided by the API response."
        ),
    }


search_flights_tool = StructuredTool.from_function(
    coroutine=_search_flights,
    name="search_flights",
    description=(
        "Search worldwide flight data between an origin and destination "
        "for a given date. Use this when the user asks about flights or "
        "flight schedules. Returns real aviation data from Aviationstack. "
        "Do not invent prices, availability, or flight details."
    ),
    args_schema=FlightSearchInput,
)