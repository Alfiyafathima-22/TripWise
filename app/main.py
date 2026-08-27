"""
TripWise – Global AI Travel Decision Agent
FastAPI application entrypoint.

Phase 1: app skeleton, config loading, health check.
Phase 4: /api/v1/chat endpoint, wired to the LLM tool-calling agent.
"""

from fastapi import FastAPI

from app.agent import run_agent
from app.core.config import get_settings
from app.schemas.chat_schemas import ChatRequest, ChatResponse

settings = get_settings()

app = FastAPI(
    title=settings.APP_NAME,
    description="AI Agent that dynamically plans trips worldwide using "
    "real flight and places data, powered by an LLM tool-calling agent.",
    version="0.1.0",
)


@app.get("/", tags=["Health"])
def root():
    """Basic root endpoint."""
    return {"message": f"{settings.APP_NAME} API is running."}


@app.get("/health", tags=["Health"])
def health_check():
    """Health check endpoint — confirms the app and config are loaded."""
    return {
        "status": "ok",
        "app_env": settings.APP_ENV,
        "model": settings.OPENROUTER_MODEL,
    }


@app.post("/api/v1/chat", tags=["Agent"], response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    """
    Single entrypoint for the AI travel agent.

    Accepts any natural-language travel request. The LLM decides, per
    request, which tool(s) (search_flights, search_places,
    calculate_budget) — if any — are needed, calls them with real
    external APIs, and returns a final synthesized recommendation.
    """
    result = await run_agent(request.message)
    return ChatResponse(**result)
