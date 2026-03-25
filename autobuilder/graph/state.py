"""LangGraph state definitions for AutoBuilder."""

from __future__ import annotations

import operator
from typing import Annotated, Any, TypedDict


class BranchState(TypedDict):
    branch_id: str
    label: str          # safe|fast|ambitious|weird|hybrid
    strategy_summary: str
    strategy_details: dict
    score: float
    iteration: int
    artifacts: list[dict]
    eval_results: dict  # metric -> score
    critique: list[str]
    status: str         # pending|building|built|evaluating|done|pruned


class BudgetState(TypedDict):
    llm_calls_used: int
    wall_time_start: float
    branches_pruned: int
    iterations_used: dict  # branch_id -> count


class GraphState(TypedDict):
    # Identity
    run_id: str
    user_id: str
    objective: str
    constraints: dict

    # Phase tracking
    current_phase: str  # init|research|architecture|selection|building|evaluation|critique|memory|reporting|done
    phase_history: Annotated[list[str], operator.add]

    # Agent outputs
    research_findings: Annotated[list[dict], operator.add]
    strategies: list[dict]
    branches: dict  # branch_id -> BranchState
    active_branch_id: str | None
    selected_branch_ids: list[str]

    # Budget
    budget: BudgetState

    # Final outputs
    winner_branch_id: str | None
    final_report: dict | None

    # Routing
    next_agent: str | None
    error: str | None
    messages: Annotated[list, operator.add]
