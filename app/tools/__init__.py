"""
LangChain tools package.

Exposes ALL_TOOLS — the complete list of tools the agent can choose from.
The agent (Phase 4) decides dynamically, per user request, which of these
(if any) to call. No tool-selection if/else logic lives here or anywhere
else in the codebase.
"""

from app.tools.budget_tool import calculate_budget_tool
from app.tools.flight_tool import search_flights_tool
from app.tools.places_tool import search_places_tool

ALL_TOOLS = [search_flights_tool, search_places_tool, calculate_budget_tool]

__all__ = [
    "search_flights_tool",
    "search_places_tool",
    "calculate_budget_tool",
    "ALL_TOOLS",
]
