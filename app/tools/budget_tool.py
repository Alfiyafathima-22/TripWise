"""
LangChain tool: calculate_budget

Performs arithmetic ONLY on real figures the LLM has already obtained
(e.g. flight prices from a prior search_flights call, or a daily-expense
estimate the user explicitly stated). This tool never invents prices —
it strictly aggregates numbers passed in as arguments.
"""

from langchain_core.tools import StructuredTool

from app.schemas.tool_schemas import BudgetCalculationInput


def _calculate_budget(
    num_travelers: int,
    num_days: int,
    flight_cost_per_person: float | None = None,
    flight_cost_total: float | None = None,
    daily_expense_per_person: float | None = None,
    currency: str = "INR",
    user_budget_cap: float | None = None,
) -> dict:
    """Sync implementation backing the calculate_budget tool."""
    if num_travelers <= 0 or num_days <= 0:
        return {"error": "num_travelers and num_days must both be positive integers."}

    # Resolve total flight cost from whichever figure was provided.
    resolved_flight_total = 0.0
    flight_cost_included = False
    if flight_cost_total is not None:
        resolved_flight_total = flight_cost_total
        flight_cost_included = True
    elif flight_cost_per_person is not None:
        resolved_flight_total = flight_cost_per_person * num_travelers
        flight_cost_included = True

    # Resolve total daily-expense cost, if a real figure was supplied.
    resolved_daily_total = 0.0
    daily_expense_included = False
    if daily_expense_per_person is not None:
        resolved_daily_total = daily_expense_per_person * num_travelers * num_days
        daily_expense_included = True

    grand_total = resolved_flight_total + resolved_daily_total

    within_budget = None
    remaining_budget = None
    if user_budget_cap is not None:
        within_budget = grand_total <= user_budget_cap
        remaining_budget = round(user_budget_cap - grand_total, 2)

    return {
        "currency": currency,
        "num_travelers": num_travelers,
        "num_days": num_days,
        "flight_cost_total": round(resolved_flight_total, 2)
        if flight_cost_included
        else None,
        "daily_expenses_total": round(resolved_daily_total, 2)
        if daily_expense_included
        else None,
        "estimated_grand_total": round(grand_total, 2),
        "user_budget_cap": user_budget_cap,
        "within_budget": within_budget,
        "remaining_budget": remaining_budget,
        "note": (
            "This total only includes cost components that were actually "
            "provided (e.g. real flight prices). Any component not "
            "supplied (such as accommodation, if unknown) is excluded "
            "rather than estimated with a made-up figure."
        ),
    }


calculate_budget_tool = StructuredTool.from_function(
    func=_calculate_budget,
    name="calculate_budget",
    description=(
        "Calculate the estimated total trip cost by aggregating REAL "
        "figures already obtained — e.g. flight prices from a prior "
        "search_flights call, and/or a daily expense figure explicitly "
        "given by the user. Never pass invented or guessed prices into "
        "this tool. Use this after gathering flight (and optionally "
        "other) cost data, when the user wants a budget estimate or asks "
        "whether a trip fits within their stated budget."
    ),
    args_schema=BudgetCalculationInput,
)
