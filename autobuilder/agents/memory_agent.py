"""Memory agent — persists learnings from completed branches."""

from __future__ import annotations

from typing import Any

import structlog

from .base import BaseAgent
from ..graph.state import GraphState

log = structlog.get_logger()

_STOP_WORDS = {
    "a", "an", "the", "and", "or", "but", "in", "on", "at", "to", "for",
    "of", "with", "by", "from", "is", "are", "was", "were", "be", "been",
    "build", "create", "make", "write", "implement", "simple", "basic",
    "python", "using", "use", "which", "into", "as", "that", "this",
}


def _extract_domain_tags(objective: str, n: int = 2) -> list[str]:
    words = [w.lower().strip(".,!?") for w in objective.split()]
    return [w for w in words if w and w not in _STOP_WORDS][:n]


class MemoryAgent(BaseAgent):
    name = "memory"

    async def run(self, state: GraphState) -> dict[str, Any]:
        run_id = state.get("run_id", "")
        user_id = state.get("user_id", "")
        objective = state.get("objective", "")
        branches = state.get("branches", {})

        log.info("memory.start", run_id=run_id, branch_count=len(branches))

        from ..config.loader import load_settings
        settings = load_settings()

        try:
            from ..memory.store import MemoryStore
            store = MemoryStore(db_path=settings.db_path, user_id=user_id)
            domain_tags = _extract_domain_tags(objective)

            for branch_id, branch in branches.items():
                status = branch.get("status", "pending")
                score = branch.get("score", 0.0)
                strategy_summary = branch.get("strategy_summary", "")
                label = branch.get("label", "unknown")
                eval_results = branch.get("eval_results", {})

                if status == "done" and score > 0.7:
                    # Save winning pattern
                    await store.save(
                        entry_type="winning_pattern",
                        content={
                            "branch_id": branch_id,
                            "label": label,
                            "strategy_summary": strategy_summary,
                            "score": score,
                            "eval_results": eval_results,
                            "objective_snippet": objective[:100],
                        },
                        tags=domain_tags + [label, "winning"],
                        source_run_id=run_id,
                        relevance_score=score,
                    )
                    log.info("memory.saved_winning", branch_id=branch_id, score=score)

                elif status == "pruned":
                    critique = branch.get("critique", [])
                    await store.save(
                        entry_type="failure",
                        content={
                            "branch_id": branch_id,
                            "label": label,
                            "strategy_summary": strategy_summary,
                            "score": score,
                            "failure_modes": critique,
                            "objective_snippet": objective[:100],
                        },
                        tags=domain_tags + [label, "pruned"],
                        source_run_id=run_id,
                        relevance_score=max(0.1, score),
                    )
                    log.info("memory.saved_failure", branch_id=branch_id, score=score)

            # Always save a lesson entry summarizing what was learned
            done_branches = [b for b in branches.values() if b.get("status") == "done"]
            pruned_branches = [b for b in branches.values() if b.get("status") == "pruned"]
            best_score = max((b.get("score", 0) for b in done_branches), default=0.0)

            await store.save(
                entry_type="lesson",
                content={
                    "run_id": run_id,
                    "objective": objective,
                    "branches_done": len(done_branches),
                    "branches_pruned": len(pruned_branches),
                    "best_score": best_score,
                    "domain_tags": domain_tags,
                    "lesson": (
                        f"Ran {len(branches)} branches for objective: {objective[:60]}. "
                        f"Best score: {best_score:.2f}. "
                        f"Successful: {len(done_branches)}, Pruned: {len(pruned_branches)}."
                    ),
                },
                tags=domain_tags + ["lesson"],
                source_run_id=run_id,
                relevance_score=0.8,
            )
            log.info("memory.saved_lesson", run_id=run_id)

        except Exception as exc:
            log.warning("memory.error", error=str(exc))

        return {"current_phase": "memory"}
