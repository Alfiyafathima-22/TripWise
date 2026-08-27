"""
TripWise agent core.

Wires an OpenRouter chat model (via langchain-openai's ChatOpenAI, pointed
at OpenRouter's OpenAI-compatible endpoint) to ALL_TOOLS and runs a
standard tool-calling loop:

    user message -> LLM -> (tool_calls?) -> execute tool(s) -> feed
    ToolMessage(s) back to the LLM -> repeat until the LLM returns a
    plain text answer.

Tool selection is entirely the LLM's decision (via .bind_tools()) — this
module never inspects the user's message for keywords, and never decides
which tool(s) to call. It only executes whatever the LLM asks for and
loops the results back.
"""

import json
import logging
from functools import lru_cache

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_openai import ChatOpenAI

from app.core.config import get_settings
from app.tools import ALL_TOOLS

logger = logging.getLogger(__name__)

settings = get_settings()

SYSTEM_PROMPT = (
    "You are TripWise, an AI travel-planning agent that helps users plan "
    "trips to ANY destination worldwide.\n\n"
    "You have access to tools that call real, live external APIs "
    "(flights, places, budget calculation). You do not have any built-in "
    "knowledge of current flight prices, attractions, or costs — you must "
    "call the appropriate tool(s) to get real data whenever the user's "
    "request needs it.\n\n"
    "Guidelines:\n"
    "- Decide for yourself which tool(s) are needed based on the user's "
    "request. Simple requests may need only one tool; a full trip-planning "
    "request may need several, called one after another.\n"
    "- If a later tool needs a result from an earlier tool (e.g. "
    "calculate_budget needs a flight price from search_flights), call "
    "them in that order and use the real value returned — never invent, "
    "estimate, or guess a number, price, place, or date.\n"
    "- If the user gives a relative date (e.g. 'next month'), ask for a "
    "specific date only if you cannot reasonably infer one; otherwise "
    "proceed with the best specific date.\n"
    "- If a tool call fails or returns no results, tell the user plainly "
    "instead of making something up.\n"
    "- Once you have all the real data you need, write a clear, helpful "
    "final answer synthesizing the results — do not just dump raw tool "
    "output."
)

# Maximum LLM<->tool round trips for a single user message, as a safety
# bound against runaway loops. Not a hardcoded tool-selection limit —
# just a circuit breaker.
MAX_TOOL_ITERATIONS = 6

_TOOLS_BY_NAME = {tool.name: tool for tool in ALL_TOOLS}


@lru_cache
def get_llm() -> ChatOpenAI:
    """Cached ChatOpenAI client pointed at OpenRouter, bound to ALL_TOOLS."""
    llm = ChatOpenAI(
        model=settings.OPENROUTER_MODEL,
        api_key=settings.OPENROUTER_API_KEY,
        base_url=settings.OPENROUTER_BASE_URL,
    )
    return llm.bind_tools(ALL_TOOLS)


async def _execute_tool_call(tool_call: dict) -> tuple[dict, str]:
    """
    Runs a single LLM-requested tool call and returns (record, content_str).

    record: {"tool": name, "input": args, "output": result} for the API response.
    content_str: JSON string fed back to the LLM as the ToolMessage content.
    """
    name = tool_call["name"]
    args = tool_call.get("args", {}) or {}
    tool = _TOOLS_BY_NAME.get(name)

    if tool is None:
        result = {"error": f"Unknown tool '{name}' requested by the LLM."}
    else:
        try:
            result = await tool.ainvoke(args)
        except Exception as exc:  # noqa: BLE001 - surface any tool failure to the LLM/user
            logger.exception("Tool '%s' raised an exception", name)
            result = {"error": f"Tool '{name}' failed: {exc}"}

    record = {"tool": name, "input": args, "output": result}
    content_str = result if isinstance(result, str) else json.dumps(result, default=str)
    return record, content_str


async def run_agent(user_message: str) -> dict:
    """
    Runs the full tool-calling loop for one user message.

    Returns a dict shaped like ChatResponse:
        {"reply": str, "tool_calls": [...], "error": str | None}
    """
    llm = get_llm()
    messages: list = [SystemMessage(content=SYSTEM_PROMPT), HumanMessage(content=user_message)]
    tool_call_records: list[dict] = []

    try:
        for _ in range(MAX_TOOL_ITERATIONS):
            ai_message: AIMessage = await llm.ainvoke(messages)
            messages.append(ai_message)

            tool_calls = getattr(ai_message, "tool_calls", None)
            if not tool_calls:
                # LLM produced a final natural-language answer.
                return {
                    "reply": ai_message.content or "",
                    "tool_calls": tool_call_records,
                    "error": None,
                }

            # Execute every tool call the LLM requested this turn (the LLM
            # may request more than one tool in parallel), then feed each
            # result back before asking the LLM to continue.
            for tool_call in tool_calls:
                record, content_str = await _execute_tool_call(tool_call)
                tool_call_records.append(record)
                messages.append(
                    ToolMessage(content=content_str, tool_call_id=tool_call["id"])
                )

        # Loop exhausted without a final answer — ask once more without
        # tools available so the LLM must summarize what it has.
        final = await llm.ainvoke(
            messages
            + [SystemMessage(content="Summarize your findings into a final answer now.")]
        )
        return {
            "reply": final.content or "",
            "tool_calls": tool_call_records,
            "error": None,
        }

    except Exception as exc:  # noqa: BLE001 - top-level safety net
        logger.exception("Agent run failed")
        return {
            "reply": "Sorry, something went wrong while planning your trip. Please try again.",
            "tool_calls": tool_call_records,
            "error": str(exc),
        }
