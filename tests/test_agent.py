"""
Tests for app/agent/agent.py — the OpenRouter/LangChain tool-calling loop.

The LLM (get_llm) and the tool registry (_TOOLS_BY_NAME) are both mocked,
so these tests never call OpenRouter or any real tool/external API. What
they verify is the *loop mechanics*: the agent executes whatever tool(s)
the mocked LLM decides to call, in whatever order/combination the LLM
requests, purely by tool name — there is no keyword-based or if/else
tool-selection logic anywhere in agent.py for these tests to bypass.
"""

from unittest.mock import AsyncMock, patch

from langchain_core.messages import AIMessage

import app.agent.agent as agent_module
from app.agent.agent import run_agent


class FakeTool:
    """Minimal stand-in for a LangChain StructuredTool: only .name and
    async .ainvoke(args) are exercised by the agent loop."""

    def __init__(self, name, result=None, raises=None):
        self.name = name
        self._result = result
        self._raises = raises

    async def ainvoke(self, args):
        if self._raises:
            raise self._raises
        return self._result


def _tool_call_message(tool_calls):
    return AIMessage(content="", tool_calls=tool_calls)


def _final_message(text):
    return AIMessage(content=text)


# --- Dynamic tool selection -------------------------------------------------


async def test_run_agent_no_tool_needed_direct_answer():
    """LLM decides no tool is needed and answers directly."""
    fake_llm = AsyncMock()
    fake_llm.ainvoke.return_value = _final_message("The capital of France is Paris.")

    with patch.object(agent_module, "get_llm", return_value=fake_llm):
        result = await run_agent("What is the capital of France?")

    assert result["error"] is None
    assert result["tool_calls"] == []
    assert "Paris" in result["reply"]
    fake_llm.ainvoke.assert_called_once()


async def test_run_agent_single_tool_call():
    fake_llm = AsyncMock()
    fake_llm.ainvoke.side_effect = [
        _tool_call_message(
            [
                {
                    "name": "search_flights",
                    "args": {
                        "origin": "Chennai",
                        "destination": "Paris",
                        "departure_date": "2026-09-01",
                    },
                    "id": "call_1",
                }
            ]
        ),
        _final_message("Here are your flight options."),
    ]
    fake_tools = {
        "search_flights": FakeTool(
            "search_flights", result={"offers": [{"total_price": "450"}]}
        )
    }

    with patch.object(agent_module, "get_llm", return_value=fake_llm), patch.object(
        agent_module, "_TOOLS_BY_NAME", fake_tools
    ):
        result = await run_agent("Find flights from Chennai to Paris on 2026-09-01.")

    assert result["error"] is None
    assert len(result["tool_calls"]) == 1
    assert result["tool_calls"][0]["tool"] == "search_flights"
    assert result["reply"] == "Here are your flight options."


async def test_run_agent_multiple_sequential_tool_calls():
    """Verifies multi-tool support: search_flights -> search_places ->
    calculate_budget, chained purely because the mocked LLM requested them
    in that order — nothing in agent.py special-cases these tool names."""
    fake_llm = AsyncMock()
    fake_llm.ainvoke.side_effect = [
        _tool_call_message(
            [
                {
                    "name": "search_flights",
                    "args": {
                        "origin": "Chennai",
                        "destination": "Paris",
                        "departure_date": "2026-09-01",
                    },
                    "id": "call_1",
                }
            ]
        ),
        _tool_call_message(
            [{"name": "search_places", "args": {"destination": "Paris"}, "id": "call_2"}]
        ),
        _tool_call_message(
            [
                {
                    "name": "calculate_budget",
                    "args": {"num_travelers": 1, "num_days": 5, "flight_cost_total": 45000},
                    "id": "call_3",
                }
            ]
        ),
        _final_message("Here is your full trip plan."),
    ]
    fake_tools = {
        "search_flights": FakeTool(
            "search_flights", result={"offers": [{"total_price": "45000"}]}
        ),
        "search_places": FakeTool("search_places", result={"places": [{"name": "Louvre"}]}),
        "calculate_budget": FakeTool(
            "calculate_budget", result={"estimated_grand_total": 45000}
        ),
    }

    with patch.object(agent_module, "get_llm", return_value=fake_llm), patch.object(
        agent_module, "_TOOLS_BY_NAME", fake_tools
    ):
        result = await run_agent(
            "Plan a trip from Chennai to Paris under 150000 INR and suggest "
            "historical places."
        )

    called = [rec["tool"] for rec in result["tool_calls"]]
    assert called == ["search_flights", "search_places", "calculate_budget"]
    assert result["reply"] == "Here is your full trip plan."


async def test_run_agent_parallel_tool_calls_in_one_turn():
    """LLM may request more than one tool within a single turn."""
    fake_llm = AsyncMock()
    fake_llm.ainvoke.side_effect = [
        _tool_call_message(
            [
                {
                    "name": "search_flights",
                    "args": {
                        "origin": "Chennai",
                        "destination": "Paris",
                        "departure_date": "2026-09-01",
                    },
                    "id": "call_1",
                },
                {"name": "search_places", "args": {"destination": "Paris"}, "id": "call_2"},
            ]
        ),
        _final_message("Combined result."),
    ]
    fake_tools = {
        "search_flights": FakeTool("search_flights", result={"offers": []}),
        "search_places": FakeTool("search_places", result={"places": []}),
    }

    with patch.object(agent_module, "get_llm", return_value=fake_llm), patch.object(
        agent_module, "_TOOLS_BY_NAME", fake_tools
    ):
        result = await run_agent("Plan Chennai to Paris and show me places too.")

    assert len(result["tool_calls"]) == 2
    # Both tool calls from the single LLM turn were executed before the
    # LLM was asked to continue — i.e. only 2 ainvoke calls total.
    assert fake_llm.ainvoke.call_count == 2


# --- Error handling ----------------------------------------------------------


async def test_run_agent_unknown_tool_name_handled_gracefully():
    """Tool failure: LLM requests a tool name that doesn't exist."""
    fake_llm = AsyncMock()
    fake_llm.ainvoke.side_effect = [
        _tool_call_message([{"name": "book_hotel", "args": {}, "id": "call_1"}]),
        _final_message("I can't book hotels, but here's what I can help with."),
    ]

    with patch.object(agent_module, "get_llm", return_value=fake_llm), patch.object(
        agent_module, "_TOOLS_BY_NAME", {}
    ):
        result = await run_agent("Book me a hotel.")

    assert result["tool_calls"][0]["tool"] == "book_hotel"
    assert "error" in result["tool_calls"][0]["output"]
    assert result["error"] is None  # agent run itself still succeeds


async def test_run_agent_tool_execution_failure_is_caught_and_surfaced():
    """Tool failure: an exception raised inside a tool must not crash the
    agent loop — it's surfaced as a tool result so the LLM can react."""
    fake_llm = AsyncMock()
    fake_llm.ainvoke.side_effect = [
        _tool_call_message(
            [
                {
                    "name": "search_flights",
                    "args": {
                        "origin": "Chennai",
                        "destination": "Paris",
                        "departure_date": "2026-09-01",
                    },
                    "id": "call_1",
                }
            ]
        ),
        _final_message("Sorry, I couldn't retrieve flights."),
    ]
    fake_tools = {
        "search_flights": FakeTool(
            "search_flights", raises=RuntimeError("network unreachable")
        )
    }

    with patch.object(agent_module, "get_llm", return_value=fake_llm), patch.object(
        agent_module, "_TOOLS_BY_NAME", fake_tools
    ):
        result = await run_agent("Find flights from Chennai to Paris.")

    assert "error" in result["tool_calls"][0]["output"]
    assert result["error"] is None


async def test_run_agent_llm_failure_returns_safe_error_response():
    """LLM failure: OpenRouter/LLM call itself raises. The agent must catch
    it, never raise out of run_agent, and report the error field."""
    fake_llm = AsyncMock()
    fake_llm.ainvoke.side_effect = RuntimeError("OpenRouter unreachable")

    with patch.object(agent_module, "get_llm", return_value=fake_llm):
        result = await run_agent("Plan a trip to Tokyo.")

    assert result["error"] is not None
    assert "OpenRouter unreachable" in result["error"]
    assert result["reply"]  # non-empty safe fallback message


async def test_run_agent_stops_at_max_iterations_and_forces_summary():
    """If the LLM keeps requesting tools indefinitely, the loop's iteration
    cap kicks in and forces a final summarization call instead of looping
    forever."""
    fake_llm = AsyncMock()
    looping_message = _tool_call_message(
        [{"name": "search_places", "args": {"destination": "Paris"}, "id": "call_x"}]
    )
    fake_llm.ainvoke.side_effect = [looping_message] * agent_module.MAX_TOOL_ITERATIONS + [
        _final_message("Forced summary.")
    ]
    fake_tools = {"search_places": FakeTool("search_places", result={"places": []})}

    with patch.object(agent_module, "get_llm", return_value=fake_llm), patch.object(
        agent_module, "_TOOLS_BY_NAME", fake_tools
    ):
        result = await run_agent("Keep looking for places forever.")

    assert result["reply"] == "Forced summary."
    assert len(result["tool_calls"]) == agent_module.MAX_TOOL_ITERATIONS
