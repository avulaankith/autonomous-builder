"""Conditional edge routing functions for AutoBuilder graph."""

from __future__ import annotations

import time

from langgraph.graph import END

from .state import GraphState
from ..config.loader import load_settings


def should_terminate(state: GraphState) -> bool:
    """Return True if the graph should stop."""
    if state.get("error"):
        return True
    if state.get("current_phase") == "done":
        return True

    settings = load_settings()
    budget = state.get("budget", {})

    if budget.get("llm_calls_used", 0) >= settings.budget.max_total_llm_calls:
        return True

    wall_start = budget.get("wall_time_start", time.time())
    if (time.time() - wall_start) >= settings.budget.max_wall_time_seconds:
        return True

    return False


def _detect_loop(state: GraphState) -> bool:
    """Detect if the same (phase, branch) pair has repeated 3+ times."""
    history = state.get("phase_history", [])
    phase = state.get("current_phase", "")
    branch = state.get("active_branch_id", "none")
    key = f"{phase}:{branch}"
    count = sum(1 for h in history if h == key)
    return count >= 6


def _next_branch_or_report(state: GraphState) -> str:
    """After critique, decide: refine current, next pending branch, or report."""
    from ..config.loader import load_settings
    settings = load_settings()
    branches = state.get("branches", {})

    # Check if the active branch needs refinement
    # Use branch["recommendation"] (set by critic) and branch["iteration"] (incremented by builder)
    MAX_REFINE = 2  # max refinement passes per branch to prevent budget exhaustion
    active_id = state.get("active_branch_id")
    if active_id:
        branch = branches.get(active_id, {})
        recommendation = branch.get("recommendation", "continue")
        iteration = branch.get("iteration", 0)
        if recommendation == "refine" and iteration < MAX_REFINE:
            return "builder"

    # No refine needed — look for next pending branch
    pending = [
        bid for bid, b in branches.items()
        if b.get("status") == "pending"
    ]
    if pending:
        return "builder"
    # All branches done — go through memory first, then report
    return "memory"


def route_from_orchestrator(state: GraphState) -> str:
    """Main routing function called after orchestrator node."""
    if should_terminate(state):
        return END

    if _detect_loop(state):
        return END

    phase = state.get("current_phase", "init")

    if phase == "init":
        return "research"
    elif phase == "research":
        return "architect"
    elif phase == "architecture":
        return "branch_selector"
    elif phase == "selection":
        active = state.get("active_branch_id")
        if active:
            return "builder"
        return "report_generator"
    elif phase == "building":
        active = state.get("active_branch_id")
        if active:
            branch = state.get("branches", {}).get(active, {})
            if branch.get("status") == "built":
                return "evaluator"
        return "builder"
    elif phase == "evaluation":
        return "critic"
    elif phase == "critique":
        return _next_branch_or_report(state)
    elif phase == "memory":
        return "report_generator"
    elif phase == "reporting":
        return "memory"
    else:
        return END
