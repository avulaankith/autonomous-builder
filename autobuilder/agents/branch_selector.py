"""Branch selector agent — selects which branches to build."""

from __future__ import annotations

from typing import Any

import structlog

from .base import BaseAgent
from ..graph.state import GraphState, BranchState
from ..config.loader import load_settings
from ..utils.ids import new_ulid

log = structlog.get_logger()


class BranchSelectorAgent(BaseAgent):
    name = "branch_selector"

    async def run(self, state: GraphState) -> dict[str, Any]:
        strategies = state.get("strategies", [])
        settings = load_settings()
        objective = state.get("objective", "")
        run_id = state.get("run_id", "")
        log.info("branch_selector.start", strategy_count=len(strategies))

        if not strategies:
            return {"current_phase": "selection", "active_branch_id": None}

        # Get memory bonus for each strategy
        memory_bonuses: dict[str, float] = {}
        try:
            from ..memory.retriever import MemoryRetriever
            from ..agents.research import _extract_domain_tags
            user_id = state.get("user_id", "")
            if user_id:
                retriever = MemoryRetriever(
                    db_path=settings.db_path, user_id=user_id
                )
                domain_tags = _extract_domain_tags(objective)
                winning = await retriever.get_winning_patterns(domain_tags)
                # Map label -> bonus based on past wins
                label_wins: dict[str, int] = {}
                for entry in winning:
                    lbl = entry.content.get("label", "")
                    label_wins[lbl] = label_wins.get(lbl, 0) + 1
                max_wins = max(label_wins.values(), default=1)
                for s in strategies:
                    lbl = s.get("label", "safe")
                    memory_bonuses[s.get("id", "")] = min(
                        1.0, label_wins.get(lbl, 0) / max_wins
                    )
        except Exception as exc:
            log.warning("branch_selector.memory_error", error=str(exc))

        # Score strategies using BranchScorer (LLM-based alignment scoring)
        from ..scoring.scorer import BranchScorer
        scorer = BranchScorer()
        scored: list[tuple[float, dict]] = []
        for s in strategies:
            bonus = memory_bonuses.get(s.get("id", ""), 0.0)
            try:
                score = await scorer.score_async(s, objective=objective, memory_bonus=bonus)
            except Exception:
                score = scorer.score(s, memory_bonus=bonus)
            scored.append((score, s))

        # Sort by score descending
        scored.sort(key=lambda x: x[0], reverse=True)

        # Apply budget limit and prune below threshold
        max_branches = settings.budget.max_branches
        selected_strategies = [
            s for score, s in scored[:max_branches]
            if score >= settings.budget.min_score_to_proceed
        ]

        if not selected_strategies:
            log.warning("branch_selector.all_pruned")
            return {"current_phase": "reporting", "active_branch_id": None, "branches": {}}

        # Create branch states
        branches: dict[str, BranchState] = {}
        for score, s in scored:
            bid = s.get("id") or new_ulid()
            is_selected = s in selected_strategies
            branches[bid] = BranchState(
                branch_id=bid,
                label=s.get("label", "safe"),
                strategy_summary=s.get("summary", ""),
                strategy_details=s,
                score=score,
                iteration=0,
                artifacts=[],
                eval_results={},
                critique=[],
                status="pending" if is_selected else "pruned",
            )

        # Write initial Branch records to DB
        await self._write_branches_to_db(branches, run_id, settings.db_path, scored)

        # Set active to first selected
        first_bid = next(
            b["branch_id"] for b in branches.values() if b["status"] == "pending"
        )

        return {
            "branches": branches,
            "selected_branch_ids": [
                b["branch_id"] for b in branches.values() if b["status"] == "pending"
            ],
            "active_branch_id": first_bid,
            "current_phase": "selection",
        }

    async def _write_branches_to_db(
        self,
        branches: dict,
        run_id: str,
        db_path: str,
        scored: list[tuple[float, dict]],
    ) -> None:
        """Write initial branch records to the database using the graph-state IDs."""
        if not run_id:
            return
        try:
            import json
            from ..db.connection import get_db
            score_map = {s.get("id", ""): sc for sc, s in scored}
            async with get_db(db_path) as db:
                for bid, branch in branches.items():
                    initial_score = score_map.get(bid, branch.get("score", 0.0))
                    strategy_details = branch.get("strategy_details", {})
                    await db.execute(
                        """INSERT OR IGNORE INTO branches
                           (id, run_id, label, strategy_summary, strategy_details, initial_score)
                           VALUES (?, ?, ?, ?, ?, ?)""",
                        (
                            bid,
                            run_id,
                            branch["label"],
                            branch["strategy_summary"],
                            json.dumps(strategy_details),
                            initial_score,
                        ),
                    )
                await db.commit()
        except Exception as exc:
            log.warning("branch_selector.db_error", error=str(exc))
