"""Run repository."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from ..models import Run
from .base import BaseRepository
from ...utils.ids import new_ulid


class RunRepository(BaseRepository):
    async def create(
        self,
        user_id: str,
        objective: str,
        constraints: dict | None = None,
        config_snapshot: dict | None = None,
    ) -> Run:
        run_id = new_ulid()
        await self.db.execute(
            """INSERT INTO runs (id, user_id, objective, constraints, config_snapshot)
               VALUES (?, ?, ?, ?, ?)""",
            (
                run_id,
                user_id,
                objective,
                json.dumps(constraints or {}),
                json.dumps(config_snapshot or {}),
            ),
        )
        await self.db.commit()
        return await self.get(run_id)

    async def get(self, run_id: str) -> Run | None:
        async with self.db.execute(
            "SELECT id, user_id, objective, constraints, status, config_snapshot, "
            "winner_branch_id, started_at, completed_at, created_at, error_message "
            "FROM runs WHERE id = ?",
            (run_id,),
        ) as cursor:
            row = await cursor.fetchone()
        return Run.from_row(row) if row else None

    async def update_status(
        self,
        run_id: str,
        status: str,
        error_message: str | None = None,
        winner_branch_id: str | None = None,
    ) -> None:
        now = datetime.now(timezone.utc).isoformat()
        if status == "running":
            await self.db.execute(
                "UPDATE runs SET status=?, started_at=? WHERE id=?",
                (status, now, run_id),
            )
        elif status in ("completed", "failed", "cancelled"):
            await self.db.execute(
                "UPDATE runs SET status=?, completed_at=?, error_message=?, winner_branch_id=? WHERE id=?",
                (status, now, error_message, winner_branch_id, run_id),
            )
        else:
            await self.db.execute(
                "UPDATE runs SET status=? WHERE id=?", (status, run_id)
            )
        await self.db.commit()

    async def list(
        self,
        user_id: str | None = None,
        status: str | None = None,
        limit: int = 20,
    ) -> list[Run]:
        query = (
            "SELECT id, user_id, objective, constraints, status, config_snapshot, "
            "winner_branch_id, started_at, completed_at, created_at, error_message "
            "FROM runs WHERE 1=1"
        )
        params: list = []
        if user_id:
            query += " AND user_id=?"
            params.append(user_id)
        if status:
            query += " AND status=?"
            params.append(status)
        query += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)

        async with self.db.execute(query, params) as cursor:
            rows = await cursor.fetchall()
        return [Run.from_row(r) for r in rows]
