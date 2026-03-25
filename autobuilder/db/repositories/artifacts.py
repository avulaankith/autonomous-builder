"""Artifact repository."""

from __future__ import annotations

from ..models import Artifact
from .base import BaseRepository
from ...utils.ids import new_ulid


class ArtifactRepository(BaseRepository):
    async def create(
        self,
        branch_id: str,
        run_id: str,
        kind: str,
        path: str,
        content_hash: str | None = None,
    ) -> Artifact:
        artifact_id = new_ulid()
        await self.db.execute(
            "INSERT INTO artifacts (id, branch_id, run_id, kind, path, content_hash) VALUES (?,?,?,?,?,?)",
            (artifact_id, branch_id, run_id, kind, path, content_hash),
        )
        await self.db.commit()
        return await self.get(artifact_id)

    async def get(self, artifact_id: str) -> Artifact | None:
        async with self.db.execute(
            "SELECT id, branch_id, run_id, kind, path, content_hash, created_at FROM artifacts WHERE id=?",
            (artifact_id,),
        ) as cursor:
            row = await cursor.fetchone()
        return Artifact.from_row(row) if row else None

    async def list_by_branch(self, branch_id: str) -> list[Artifact]:
        async with self.db.execute(
            "SELECT id, branch_id, run_id, kind, path, content_hash, created_at "
            "FROM artifacts WHERE branch_id=?",
            (branch_id,),
        ) as cursor:
            rows = await cursor.fetchall()
        return [Artifact.from_row(r) for r in rows]
