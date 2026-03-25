"""Memory store — write path."""

from __future__ import annotations

import structlog

from ..db.connection import get_db
from ..db.repositories.memory import MemoryRepository

log = structlog.get_logger()


class MemoryStore:
    def __init__(self, db_path: str, user_id: str):
        self.db_path = db_path
        self.user_id = user_id

    async def save(
        self,
        entry_type: str,
        content: dict,
        tags: list[str] | None = None,
        source_run_id: str | None = None,
        relevance_score: float = 1.0,
    ) -> str:
        async with get_db(self.db_path) as db:
            repo = MemoryRepository(db)
            entry = await repo.create(
                user_id=self.user_id,
                entry_type=entry_type,
                content=content,
                tags=tags or [],
                source_run_id=source_run_id,
                relevance_score=relevance_score,
            )
        log.debug("memory.saved", entry_id=entry.id, entry_type=entry_type)
        return entry.id
