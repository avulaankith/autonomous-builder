"""Memory entry repository."""

from __future__ import annotations

import json

from ..models import MemoryEntry
from .base import BaseRepository
from ...utils.ids import new_ulid


class MemoryRepository(BaseRepository):
    async def create(
        self,
        user_id: str,
        entry_type: str,
        content: dict,
        tags: list[str] | None = None,
        source_run_id: str | None = None,
        relevance_score: float = 1.0,
    ) -> MemoryEntry:
        entry_id = new_ulid()
        await self.db.execute(
            """INSERT INTO memory_entries
               (id, user_id, entry_type, content, tags, source_run_id, relevance_score)
               VALUES (?,?,?,?,?,?,?)""",
            (
                entry_id, user_id, entry_type,
                json.dumps(content),
                json.dumps(tags or []),
                source_run_id,
                relevance_score,
            ),
        )
        await self.db.commit()
        return await self.get(entry_id)

    async def get(self, entry_id: str) -> MemoryEntry | None:
        async with self.db.execute(
            "SELECT id, user_id, entry_type, content, tags, source_run_id, "
            "created_at, relevance_score FROM memory_entries WHERE id=?",
            (entry_id,),
        ) as cursor:
            row = await cursor.fetchone()
        return MemoryEntry.from_row(row) if row else None

    async def query_by_tags(
        self, user_id: str, tags: list[str], limit: int = 10
    ) -> list[MemoryEntry]:
        """Return entries that contain ANY of the given tags."""
        async with self.db.execute(
            "SELECT id, user_id, entry_type, content, tags, source_run_id, "
            "created_at, relevance_score FROM memory_entries "
            "WHERE user_id=? ORDER BY relevance_score DESC, created_at DESC LIMIT ?",
            (user_id, limit * 3),  # over-fetch then filter
        ) as cursor:
            rows = await cursor.fetchall()

        entries = [MemoryEntry.from_row(r) for r in rows]
        if not tags:
            return entries[:limit]

        tag_set = set(tags)
        matched = [e for e in entries if set(e.tags) & tag_set]
        return matched[:limit]

    async def list_by_user(self, user_id: str, limit: int = 20) -> list[MemoryEntry]:
        async with self.db.execute(
            "SELECT id, user_id, entry_type, content, tags, source_run_id, "
            "created_at, relevance_score FROM memory_entries "
            "WHERE user_id=? ORDER BY created_at DESC LIMIT ?",
            (user_id, limit),
        ) as cursor:
            rows = await cursor.fetchall()
        return [MemoryEntry.from_row(r) for r in rows]
