"""Evaluator agent — runs EvaluationRunner and records results."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import structlog

from .base import BaseAgent
from ..graph.state import GraphState

log = structlog.get_logger()


class EvaluatorAgent(BaseAgent):
    name = "evaluator"

    async def run(self, state: GraphState) -> dict[str, Any]:
        active_id = state.get("active_branch_id")
        log.info("evaluator.start", branch_id=active_id)

        if not active_id:
            return {"current_phase": "evaluation"}

        branches = dict(state.get("branches", {}))
        if active_id not in branches:
            return {"current_phase": "evaluation"}

        branch = dict(branches[active_id])
        objective = state.get("objective", "")
        run_id = state.get("run_id", "unknown")

        from ..config.loader import load_settings
        settings = load_settings()
        branch_dir = str(Path(settings.runs_dir) / run_id / active_id)

        # Sync status to DB immediately
        await self._update_branch_evaluating_in_db(active_id, settings.db_path)

        # Run evaluation
        llm_calls = 0
        try:
            from ..evaluation.runner import EvaluationRunner
            runner = EvaluationRunner()
            eval_result = await runner.run(active_id, branch_dir, objective)

            branch["eval_results"] = eval_result.scores
            branch["score"] = eval_result.final_score
            branch["status"] = "evaluating"

            # Count LLM calls made during alignment scoring
            llm_calls = 1  # alignment metric uses 1 LLM call

            # Write evaluation results to DB
            await self._record_evaluations(
                active_id, run_id, eval_result.scores, settings.db_path
            )
            # Update branch final_score in DB
            await self._update_branch_score(
                active_id, eval_result.final_score, settings.db_path
            )

        except Exception as exc:
            log.warning("evaluator.error", branch_id=active_id, error=str(exc))
            # Fallback to neutral scores
            branch["eval_results"] = {
                "functional": 0.5,
                "quality": 0.5,
                "alignment": 0.5,
                "performance": 0.5,
            }
            branch["score"] = 0.5
            branch["status"] = "evaluating"

        branches[active_id] = branch
        patch = self._increment_llm_calls(state, llm_calls)
        patch["branches"] = branches
        patch["current_phase"] = "evaluation"
        return patch

    async def _update_branch_evaluating_in_db(
        self, branch_id: str, db_path: str
    ) -> None:
        try:
            from ..db.connection import get_db
            from ..db.repositories.branches import BranchRepository
            async with get_db(db_path) as db:
                repo = BranchRepository(db)
                await repo.update_status(branch_id, "evaluating")
        except Exception as exc:
            log.warning("evaluator.db_status_error", error=str(exc))

    async def _record_evaluations(
        self,
        branch_id: str,
        run_id: str,
        scores: dict[str, float],
        db_path: str,
    ) -> None:
        try:
            from ..db.connection import get_db
            from ..db.repositories.evaluations import EvaluationRepository
            async with get_db(db_path) as db:
                repo = EvaluationRepository(db)
                for metric, score in scores.items():
                    await repo.create(
                        branch_id=branch_id,
                        run_id=run_id,
                        metric=metric,
                        score=score,
                        details={"auto_evaluated": True},
                    )
        except Exception as exc:
            log.warning("evaluator.db_error", error=str(exc))

    async def _update_branch_score(
        self, branch_id: str, final_score: float, db_path: str
    ) -> None:
        try:
            from ..db.connection import get_db
            from ..db.repositories.branches import BranchRepository
            async with get_db(db_path) as db:
                repo = BranchRepository(db)
                await repo.update_score(branch_id, final_score)
        except Exception as exc:
            log.warning("evaluator.branch_update_error", error=str(exc))
