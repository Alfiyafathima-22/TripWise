"""
Pydantic input schemas for the LangChain tools.

These define exactly what arguments each tool accepts, which LangChain
uses to generate the tool-calling schema shown to the LLM. Field
descriptions guide the LLM on how/when to populate each argument —
this is what enables dynamic, non-hardcoded tool usage.
"""

from typing import Optional

from pydantic import BaseModel, Field


class FlightSearchInput(BaseModel):
    origin: str = Field(
        ...,
        description="Departure city or airport name (e.g. 'Chennai') or "
        "IATA code (e.g. 'MAA'). Any city in the world is supported.",
    )
    destination: str = Field(
        ...,
        description="Arrival city or airport name (e.g. 'Paris') or IATA "
        "code (e.g. 'CDG'). Any city in the world is supported.",
    )
    departure_date: str = Field(
        ..., description="Departure date in YYYY-MM-DD format."
    )
    return_date: Optional[str] = Field(
        None,
        description="Return date in YYYY-MM-DD format, if this is a "
        "round trip. Omit for one-way searches.",
    )
    adults: int = Field(1, description="Number of adult passengers.")
    travel_class: Optional[str] = Field(
        None,
        description="Optional cabin class: ECONOMY, PREMIUM_ECONOMY, "
        "BUSINESS, or FIRST.",
    )


class PlacesSearchInput(BaseModel):
    destination: str = Field(
        ...,
        description="City or place name to search attractions in (e.g. "
        "'Paris, France'). Any location worldwide is supported.",
    )
    preferences: Optional[list[str]] = Field(
        None,
        description="User's stated interests, e.g. ['museums', "
        "'historical places', 'nature']. Used to filter place categories. "
        "Omit for general top attractions.",
    )
    radius_meters: int = Field(
        10000, description="Search radius around the destination center, in meters."
    )
    limit: int = Field(10, description="Maximum number of places to return.")


class BudgetCalculationInput(BaseModel):
    num_travelers: int = Field(
        ..., description="Total number of people traveling."
    )
    num_days: int = Field(..., description="Total trip duration in days.")
    flight_cost_per_person: Optional[float] = Field(
        None,
        description="Round-trip (or one-way, as applicable) flight cost "
        "PER PERSON, taken directly from a prior search_flights tool "
        "result. Do not estimate or invent this value.",
    )
    flight_cost_total: Optional[float] = Field(
        None,
        description="Total flight cost for ALL travelers combined, if "
        "already computed. Provide either this OR "
        "flight_cost_per_person, not a made-up number.",
    )
    daily_expense_per_person: Optional[float] = Field(
        None,
        description="Estimated daily spend per person (accommodation + "
        "food + local transport + activities combined), ONLY if this "
        "figure was explicitly provided by the user or derived from real "
        "data already gathered. Do not invent this if unknown — omit it "
        "instead and only the flight cost will be totaled.",
    )
    currency: str = Field(
        "INR", description="Currency code for the amounts provided, e.g. INR, USD."
    )
    user_budget_cap: Optional[float] = Field(
        None,
        description="The user's stated total budget limit, if any, in the "
        "same currency. Used to check whether the trip fits within budget.",
    )
