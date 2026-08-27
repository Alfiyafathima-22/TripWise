"""
Agent package.

Exposes run_agent — the entrypoint that drives the LLM tool-calling loop
over ALL_TOOLS. See app/agent/agent.py for the implementation.
"""

from app.agent.agent import run_agent

__all__ = ["run_agent"]
