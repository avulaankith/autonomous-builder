"""Graph execution runner."""

from __future__ import annotations

import time
from pathlib import Path

import structlog
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from .builder_graph import build_graph
from .state import GraphState
from ..config.settings import Settings

log = structlog.get_logger()


async def run_graph(
    run_id: str,
    user_id: str,
    objective: str,
    constraints: dict,
    settings: Settings,
) -> GraphState:
    """Execute the AutoBuilder graph for a given run."""
    checkpoint_path = settings.checkpoint_db_path
    Path(checkpoint_path).parent.mkdir(parents=True, exist_ok=True)

    initial_state: GraphState = {
        "run_id": run_id,
        "user_id": user_id,
        "objective": objective,
        "constraints": constraints,
        "current_phase": "init",
        "phase_history": [],
        "research_findings": [],
        "strategies": [],
        "branches": {},
        "active_branch_id": None,
        "selected_branch_ids": [],
        "budget": {
            "llm_calls_used": 0,
            "wall_time_start": time.time(),
            "branches_pruned": 0,
            "iterations_used": {},
        },
        "winner_branch_id": None,
        "final_report": None,
        "next_agent": None,
        "error": None,
        "messages": [],
    }

    config = {"configurable": {"thread_id": run_id}}

    # Mark run as running in DB
    await _update_run_status(run_id, "running", settings.db_path)

    final_state = None
    error_msg = None
    winner_branch_id = None  # Track across all events

    try:
        async with AsyncSqliteSaver.from_conn_string(checkpoint_path) as checkpointer:
            graph = build_graph(settings, checkpointer=checkpointer)
            log.info("graph.run.start", run_id=run_id, objective=objective[:50])

            async for event in graph.astream(initial_state, config=config):
                node_name = list(event.keys())[0] if event else "unknown"
                log.debug("graph.event", node=node_name, run_id=run_id)
                final_state = event
                # Capture winner whenever any node sets it (report_generator does)
                for node_output in event.values():
                    if isinstance(node_output, dict):
                        wid = node_output.get("winner_branch_id")
                        if wid:
                            winner_branch_id = wid

            log.info("graph.run.complete", run_id=run_id)

    except Exception as exc:
        log.error("graph.run.error", run_id=run_id, error=str(exc))
        error_msg = str(exc)

    # Mark run as completed or failed in DB
    if error_msg:
        await _update_run_status(
            run_id, "failed", settings.db_path,
            error_message=error_msg
        )
    else:
        await _update_run_status(
            run_id, "completed", settings.db_path,
            winner_branch_id=winner_branch_id
        )

    return final_state


async def _update_run_status(
    run_id: str,
    status: str,
    db_path: str,
    error_message: str | None = None,
    winner_branch_id: str | None = None,
) -> None:
    """Update run status in the domain database."""
    try:
        from ..db.connection import get_db
        from ..db.repositories.runs import RunRepository
        async with get_db(db_path) as db:
            repo = RunRepository(db)
            await repo.update_status(
                run_id=run_id,
                status=status,
                error_message=error_message,
                winner_branch_id=winner_branch_id,
            )
    except Exception as exc:
        log.warning("runner.db_status_update_failed", run_id=run_id, error=str(exc))
