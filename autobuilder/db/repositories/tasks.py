"""Task repository."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from ..models import Task
from .base import BaseRepository
from ...utils.ids import new_ulid


class TaskRepository(BaseRepository):
    async def create(
        self,
        run_id: str,
        agent: str,
        phase: str,
        branch_id: str | None = None,
        input_snapshot: dict | None = None,
    ) -> Task:
        task_id = new_ulid()
        await self.db.execute(
            """INSERT INTO tasks (id, run_id, branch_id, agent, phase, input_snapshot)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                task_id, run_id, branch_id, agent, phase,
                json.dumps(input_snapshot) if input_snapshot else None,
            ),
        )
        await self.db.commit()
        return await self.get(task_id)

    async def get(self, task_id: str) -> Task | None:
        async with self.db.execute(
            "SELECT id, run_id, branch_id, agent, phase, status, input_snapshot, "
            "output_snapshot, started_at, completed_at, error, llm_calls_used "
            "FROM tasks WHERE id=?",
            (task_id,),
        ) as cursor:
            row = await cursor.fetchone()
        return Task.from_row(row) if row else None

    async def complete(
        self,
        task_id: str,
        output_snapshot: dict | None = None,
        error: str | None = None,
        llm_calls_used: int = 0,
    ) -> None:
        now = datetime.now(timezone.utc).isoformat()
        status = "failed" if error else "done"
        await self.db.execute(
            """UPDATE tasks SET status=?, completed_at=?, output_snapshot=?,
               error=?, llm_calls_used=? WHERE id=?""",
            (
                status, now,
                json.dumps(output_snapshot) if output_snapshot else None,
                error, llm_calls_used, task_id,
            ),
        )
        await self.db.commit()

    async def list_by_run(self, run_id: str) -> list[Task]:
        async with self.db.execute(
            "SELECT id, run_id, branch_id, agent, phase, status, input_snapshot, "
            "output_snapshot, started_at, completed_at, error, llm_calls_used "
            "FROM tasks WHERE run_id=? ORDER BY started_at",
            (run_id,),
        ) as cursor:
            rows = await cursor.fetchall()
        return [Task.from_row(r) for r in rows]
