"""Evaluation repository."""

from __future__ import annotations

import json

from ..models import Evaluation
from .base import BaseRepository
from ...utils.ids import new_ulid


class EvaluationRepository(BaseRepository):
    async def create(
        self,
        branch_id: str,
        run_id: str,
        metric: str,
        score: float,
        details: dict | None = None,
    ) -> Evaluation:
        eval_id = new_ulid()
        await self.db.execute(
            "INSERT INTO evaluations (id, branch_id, run_id, metric, score, details) VALUES (?,?,?,?,?,?)",
            (eval_id, branch_id, run_id, metric, score, json.dumps(details or {})),
        )
        await self.db.commit()
        return await self.get(eval_id)

    async def get(self, eval_id: str) -> Evaluation | None:
        async with self.db.execute(
            "SELECT id, branch_id, run_id, metric, score, details, evaluated_at FROM evaluations WHERE id=?",
            (eval_id,),
        ) as cursor:
            row = await cursor.fetchone()
        return Evaluation.from_row(row) if row else None

    async def list_by_branch(self, branch_id: str) -> list[Evaluation]:
        async with self.db.execute(
            "SELECT id, branch_id, run_id, metric, score, details, evaluated_at "
            "FROM evaluations WHERE branch_id=? ORDER BY evaluated_at",
            (branch_id,),
        ) as cursor:
            rows = await cursor.fetchall()
        return [Evaluation.from_row(r) for r in rows]

    async def get_scores(self, branch_id: str) -> dict[str, float]:
        """Return latest score per metric for a branch."""
        async with self.db.execute(
            "SELECT metric, score FROM evaluations WHERE branch_id=? "
            "ORDER BY evaluated_at DESC",
            (branch_id,),
        ) as cursor:
            rows = await cursor.fetchall()
        seen: set[str] = set()
        scores: dict[str, float] = {}
        for metric, score in rows:
            if metric not in seen:
                scores[metric] = score
                seen.add(metric)
        return scores
