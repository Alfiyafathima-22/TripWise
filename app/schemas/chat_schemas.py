"""
Request/response schemas for the /api/v1/chat endpoint.

The endpoint is a single free-form entrypoint: the user sends natural
language, and the LLM agent (app/agent) dynamically decides which tools
(if any) to call. Nothing here encodes travel-specific fields — that
would reintroduce hardcoded structure the project explicitly avoids.
"""

from typing import Any, Optional

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(
        ...,
        description="The user's natural-language travel request, e.g. "
        "'Plan a trip from Chennai to Paris under ₹150000 and suggest "
        "historical places.'",
    )


class ToolCallRecord(BaseModel):
    tool: str = Field(..., description="Name of the tool that was called.")
    input: dict[str, Any] = Field(..., description="Arguments the LLM passed to the tool.")
    output: Any = Field(..., description="The tool's return value.")


class ChatResponse(BaseModel):
    reply: str = Field(..., description="Final natural-language response from the agent.")
    tool_calls: list[ToolCallRecord] = Field(
        default_factory=list,
        description="Ordered record of every tool call the agent made while "
        "handling this request, for transparency/debugging.",
    )
    error: Optional[str] = Field(
        None, description="Set if the agent run failed; `reply` will still contain a safe message."
    )
