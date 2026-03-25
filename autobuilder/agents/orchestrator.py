"""Orchestrator agent — pure control flow, no LLM calls."""

from __future__ import annotations

import time
from typing import Any

import structlog

from .base import BaseAgent
from ..graph.state import GraphState
from ..utils.ids import new_ulid

log = structlog.get_logger()


class OrchestratorAgent(BaseAgent):
    name = "orchestrator"

    async def run(self, state: GraphState) -> dict[str, Any]:
        phase = state.get("current_phase", "init")
        run_id = state.get("run_id", "")

        log.info("orchestrator.tick", phase=phase, run_id=run_id)

        # Initialize budget on first call
        if phase == "init" and not state.get("budget", {}).get("wall_time_start"):
            return {
                "budget": {
                    "llm_calls_used": 0,
                    "wall_time_start": time.time(),
                    "branches_pruned": 0,
                    "iterations_used": {},
                },
                "phase_history": [f"init:none"],
            }

        # Record phase visit for loop detection
        active = state.get("active_branch_id", "none")
        return {
            "phase_history": [f"{phase}:{active}"],
        }
