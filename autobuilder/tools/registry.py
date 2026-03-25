"""Tool registry — maps agent names to their tool lists (stub for Phase 1)."""

from __future__ import annotations

from langchain_core.tools import BaseTool


def get_tools_for_agent(agent_name: str) -> list[BaseTool]:
    """Return the tool list for a given agent. Phase 2 will return real tools."""
    return []
