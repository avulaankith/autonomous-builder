"""Memory retriever — read path."""

from __future__ import annotations

from ..db.connection import get_db
from ..db.models import MemoryEntry
from ..db.repositories.memory import MemoryRepository


class MemoryRetriever:
    def __init__(self, db_path: str, user_id: str):
        self.db_path = db_path
        self.user_id = user_id

    async def query(self, tags: list[str], limit: int = 10) -> list[MemoryEntry]:
        async with get_db(self.db_path) as db:
            repo = MemoryRepository(db)
            return await repo.query_by_tags(self.user_id, tags, limit=limit)

    async def get_winning_patterns(self, domain_tags: list[str]) -> list[MemoryEntry]:
        async with get_db(self.db_path) as db:
            repo = MemoryRepository(db)
            entries = await repo.query_by_tags(self.user_id, domain_tags, limit=20)
        return [e for e in entries if e.entry_type == "winning_pattern"]

    async def get_failures(self, domain_tags: list[str]) -> list[MemoryEntry]:
        async with get_db(self.db_path) as db:
            repo = MemoryRepository(db)
            entries = await repo.query_by_tags(self.user_id, domain_tags, limit=20)
        return [e for e in entries if e.entry_type == "failure"]
