"""Critic agent — LLM-based critique of branch results."""

from __future__ import annotations

import json
from typing import Any

import structlog

from .base import BaseAgent
from ..graph.state import GraphState
from ..utils.llm import get_fast_llm

log = structlog.get_logger()

_SYSTEM_PROMPT = (
    "You are a harsh but fair software critic. "
    "Identify concrete failure modes, hidden assumptions, and risks. "
    "Be specific and actionable. Base your recommendation on the actual scores."
)


class CriticAgent(BaseAgent):
    name = "critic"

    async def run(self, state: GraphState) -> dict[str, Any]:
        active_id = state.get("active_branch_id")
        if not active_id:
            return {"current_phase": "critique"}

        branches = dict(state.get("branches", {}))
        if active_id not in branches:
            return {"current_phase": "critique"}

        branch = dict(branches[active_id])
        log.info("critic.start", branch_id=active_id, score=branch.get("score", 0))

        llm = get_fast_llm()
        strategy_summary = branch.get("strategy_summary", "")
        eval_results = branch.get("eval_results", {})
        score = branch.get("score", 0.0)

        scores_text = "\n".join(
            f"  - {m}: {v:.2f}" for m, v in eval_results.items()
        ) or "  (no scores yet)"

        user_prompt = (
            f"Review this software branch:\n\n"
            f"Strategy: {strategy_summary}\n"
            f"Evaluation scores (0.0-1.0 scale):\n{scores_text}\n"
            f"Overall score: {score:.2f}\n\n"
            f"Provide your critique as a JSON object with exactly these keys:\n"
            f"- failure_modes: list of specific, concrete failure modes (list of strings)\n"
            f"- recommendation: one of [continue, refine, terminate]\n"
            f"- confidence: your confidence in this recommendation (0.0-1.0)\n\n"
            f"Guidance:\n"
            f"  - 'terminate' if score < 0.25 or critical structural flaws\n"
            f"  - 'refine' if score 0.25-0.6 and fixable issues exist\n"
            f"  - 'continue' if score > 0.6\n\n"
            f"Return ONLY valid JSON, no markdown."
        )

        llm_calls = 0
        try:
            resp = await llm.ainvoke([
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ])
            llm_calls += 1
            text = resp.content.strip()
            if text.startswith("```"):
                lines = text.splitlines()
                text = "\n".join(lines[1:-1] if lines[-1].strip().startswith("```") else lines[1:])
            result = json.loads(text)
            result.setdefault("failure_modes", [])
            result.setdefault("recommendation", "continue")
            result.setdefault("confidence", 0.5)
        except Exception as e:
            log.warning("critic.llm_error", error=str(e)[:80])
            # Score-based fallback
            if score < 0.25:
                result = {"failure_modes": ["Low score"], "recommendation": "terminate", "confidence": 0.8}
            elif score < 0.5:
                result = {"failure_modes": ["Moderate score — review needed"], "recommendation": "refine", "confidence": 0.6}
            else:
                result = {"failure_modes": [], "recommendation": "continue", "confidence": 0.7}
            llm_calls += 1

        recommendation = result.get("recommendation", "continue")
        confidence = float(result.get("confidence", 0.5))
        failure_modes = result.get("failure_modes", [])

        # Don't refine if branch has already been refined enough
        MAX_REFINE = 2
        if recommendation == "refine" and branch.get("iteration", 0) >= MAX_REFINE:
            recommendation = "continue"  # accept as-is, move on to next branch
            log.info("critic.refine_cap_hit", branch_id=active_id,
                     iteration=branch.get("iteration", 0))

        log.info("critic.verdict", recommendation=recommendation, confidence=confidence,
                 issues=len(failure_modes))

        # Sync branch status to DB
        run_id = state.get("run_id", "")
        await self._update_branch_status_in_db(active_id, recommendation, confidence, run_id, state)

        branch["recommendation"] = recommendation
        branch["critique"] = failure_modes

        if recommendation == "terminate" and confidence > 0.7:
            branch["status"] = "pruned"
        elif recommendation == "refine":
            # Mark for refinement — stays as "done" placeholder, builder will handle
            branch["status"] = "refine"
        else:
            branch["status"] = "done"

        branches[active_id] = branch

        # If refine, stay on this branch; otherwise advance to next pending
        if recommendation == "refine" and confidence > 0.4:
            next_pending = active_id  # route back to builder for this branch
        else:
            next_pending = next(
                (bid for bid, b in branches.items() if b.get("status") == "pending"),
                None,
            )

        patch = self._increment_llm_calls(state, llm_calls)
        patch["branches"] = branches
        patch["active_branch_id"] = next_pending
        patch["current_phase"] = "critique"
        return patch

    async def _update_branch_status_in_db(
        self, branch_id: str, recommendation: str, confidence: float,
        run_id: str, state: dict
    ) -> None:
        try:
            from ..config.loader import load_settings
            from ..db.connection import get_db
            from ..db.repositories.branches import BranchRepository
            settings = load_settings()
            if recommendation == "terminate" and confidence > 0.7:
                db_status = "pruned"
                prune_reason = "critic: low score or critical flaws"
            elif recommendation == "refine":
                db_status = "building"  # will be rebuilt
                prune_reason = None
            else:
                db_status = "done"
                prune_reason = None

            async with get_db(settings.db_path) as db:
                repo = BranchRepository(db)
                await repo.update_status(branch_id, db_status, prune_reason)
        except Exception as e:
            log.warning("critic.db_sync_error", error=str(e)[:80])
