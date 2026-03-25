"""Base agent abstract class."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

import structlog

from ..graph.state import GraphState

log = structlog.get_logger()


class BaseAgent(ABC):
    """Base class for all AutoBuilder agents."""

    name: str = "base"

    @abstractmethod
    async def run(self, state: GraphState) -> dict[str, Any]:
        """Execute the agent and return a state patch dict."""
        ...

    def _increment_llm_calls(self, state: GraphState, count: int = 1) -> dict:
        """Helper to return a budget update patch."""
        budget = dict(state.get("budget", {}))
        budget["llm_calls_used"] = budget.get("llm_calls_used", 0) + count
        return {"budget": budget}
