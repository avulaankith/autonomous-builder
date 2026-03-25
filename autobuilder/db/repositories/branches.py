"""Branch repository."""

from __future__ import annotations

import json

from ..models import Branch
from .base import BaseRepository
from ...utils.ids import new_ulid


class BranchRepository(BaseRepository):
    async def create(
        self,
        run_id: str,
        label: str,
        strategy_summary: str,
        strategy_details: dict | None = None,
        initial_score: float = 0.0,
    ) -> Branch:
        branch_id = new_ulid()
        await self.db.execute(
            """INSERT INTO branches (id, run_id, label, strategy_summary, strategy_details, initial_score)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                branch_id,
                run_id,
                label,
                strategy_summary,
                json.dumps(strategy_details or {}),
                initial_score,
            ),
        )
        await self.db.commit()
        return await self.get(branch_id)

    async def get(self, branch_id: str) -> Branch | None:
        async with self.db.execute(
            "SELECT id, run_id, label, strategy_summary, strategy_details, "
            "initial_score, final_score, status, prune_reason, created_at "
            "FROM branches WHERE id=?",
            (branch_id,),
        ) as cursor:
            row = await cursor.fetchone()
        return Branch.from_row(row) if row else None

    async def update_score(self, branch_id: str, final_score: float) -> None:
        await self.db.execute(
            "UPDATE branches SET final_score=? WHERE id=?", (final_score, branch_id)
        )
        await self.db.commit()

    async def update_status(
        self, branch_id: str, status: str, prune_reason: str | None = None
    ) -> None:
        await self.db.execute(
            "UPDATE branches SET status=?, prune_reason=? WHERE id=?",
            (status, prune_reason, branch_id),
        )
        await self.db.commit()

    async def list_by_run(self, run_id: str) -> list[Branch]:
        async with self.db.execute(
            "SELECT id, run_id, label, strategy_summary, strategy_details, "
            "initial_score, final_score, status, prune_reason, created_at "
            "FROM branches WHERE run_id=? ORDER BY initial_score DESC",
            (run_id,),
        ) as cursor:
            rows = await cursor.fetchall()
        return [Branch.from_row(r) for r in rows]
