"""Report repository."""

from __future__ import annotations

import json

from ..models import Report
from .base import BaseRepository
from ...utils.ids import new_ulid


class ReportRepository(BaseRepository):
    async def create(
        self,
        run_id: str,
        recommendation: str,
        summary: str,
        full_markdown: str,
        winner_branch_id: str | None = None,
        what_worked: list[str] | None = None,
        what_failed: list[str] | None = None,
        next_steps: list[str] | None = None,
    ) -> Report:
        report_id = new_ulid()
        await self.db.execute(
            """INSERT OR REPLACE INTO reports
               (id, run_id, winner_branch_id, recommendation, summary,
                what_worked, what_failed, next_steps, full_markdown)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (
                report_id, run_id, winner_branch_id,
                recommendation, summary,
                json.dumps(what_worked or []),
                json.dumps(what_failed or []),
                json.dumps(next_steps or []),
                full_markdown,
            ),
        )
        await self.db.commit()
        return await self.get_by_run(run_id)

    async def get_by_run(self, run_id: str) -> Report | None:
        async with self.db.execute(
            "SELECT id, run_id, winner_branch_id, recommendation, summary, "
            "what_worked, what_failed, next_steps, full_markdown, generated_at "
            "FROM reports WHERE run_id=?",
            (run_id,),
        ) as cursor:
            row = await cursor.fetchone()
        return Report.from_row(row) if row else None
