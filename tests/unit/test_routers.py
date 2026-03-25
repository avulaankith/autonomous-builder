"""Tests for graph routing logic."""

import time
from autobuilder.graph.routers import should_terminate, route_from_orchestrator
from autobuilder.graph.state import GraphState


def _base_state(**kwargs) -> GraphState:
    state = GraphState(
        run_id="test-run",
        user_id="user-1",
        objective="test",
        constraints={},
        current_phase="init",
        phase_history=[],
        research_findings=[],
        strategies=[],
        branches={},
        active_branch_id=None,
        selected_branch_ids=[],
        budget={
            "llm_calls_used": 0,
            "wall_time_start": time.time(),
            "branches_pruned": 0,
            "iterations_used": {},
        },
        winner_branch_id=None,
        final_report=None,
        next_agent=None,
        error=None,
        messages=[],
    )
    state.update(kwargs)
    return state


def test_route_init_goes_to_research():
    state = _base_state(current_phase="init")
    assert route_from_orchestrator(state) == "research"


def test_route_research_goes_to_architect():
    state = _base_state(current_phase="research")
    assert route_from_orchestrator(state) == "architect"


def test_route_architecture_goes_to_selector():
    state = _base_state(current_phase="architecture")
    assert route_from_orchestrator(state) == "branch_selector"


def test_terminate_on_error():
    state = _base_state(error="something went wrong")
    assert should_terminate(state) is True


def test_terminate_on_done_phase():
    state = _base_state(current_phase="done")
    assert should_terminate(state) is True


def test_terminate_on_llm_budget():
    from autobuilder.config.loader import load_settings
    settings = load_settings()
    state = _base_state(
        budget={
            "llm_calls_used": settings.budget.max_total_llm_calls + 1,
            "wall_time_start": time.time(),
            "branches_pruned": 0,
            "iterations_used": {},
        }
    )
    assert should_terminate(state) is True


def test_no_terminate_normally():
    state = _base_state()
    assert should_terminate(state) is False
