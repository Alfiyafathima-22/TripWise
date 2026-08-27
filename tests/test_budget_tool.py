"""
Tests for app/tools/budget_tool.py.

Pure arithmetic — no external services involved, no mocking needed.
"""

from app.tools.budget_tool import _calculate_budget, calculate_budget_tool


def test_calculate_budget_with_flight_and_daily_expense():
    result = _calculate_budget(
        num_travelers=2,
        num_days=5,
        flight_cost_per_person=30000,
        daily_expense_per_person=4000,
        currency="INR",
        user_budget_cap=150000,
    )
    assert result["flight_cost_total"] == 60000
    assert result["daily_expenses_total"] == 40000
    assert result["estimated_grand_total"] == 100000
    assert result["within_budget"] is True
    assert result["remaining_budget"] == 50000


def test_calculate_budget_over_cap():
    result = _calculate_budget(
        num_travelers=2, num_days=5, flight_cost_total=200000, user_budget_cap=150000
    )
    assert result["within_budget"] is False
    assert result["remaining_budget"] == -50000


def test_calculate_budget_invalid_input_returns_error():
    """Invalid input: num_travelers/num_days must be positive."""
    result = _calculate_budget(num_travelers=0, num_days=5)
    assert "error" in result

    result = _calculate_budget(num_travelers=2, num_days=-1)
    assert "error" in result


def test_calculate_budget_omits_uncomputed_components():
    """No invented figures: components not supplied stay None, not guessed."""
    result = _calculate_budget(num_travelers=1, num_days=3)
    assert result["flight_cost_total"] is None
    assert result["daily_expenses_total"] is None
    assert result["estimated_grand_total"] == 0.0
    assert result["within_budget"] is None


def test_calculate_budget_tool_wired_to_correct_schema():
    assert calculate_budget_tool.name == "calculate_budget"
    assert calculate_budget_tool.args_schema.__name__ == "BudgetCalculationInput"
