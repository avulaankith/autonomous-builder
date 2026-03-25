"""Tests for database migrations."""

import pytest
import aiosqlite
from autobuilder.db.migrations import apply_migrations


@pytest.mark.asyncio
async def test_apply_migrations_creates_tables(tmp_path):
    db_path = str(tmp_path / "test.db")
    await apply_migrations(db_path)

    async with aiosqlite.connect(db_path) as db:
        async with db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        ) as cursor:
            tables = [row[0] for row in await cursor.fetchall()]

    expected = {"users", "preferences", "runs", "branches", "tasks",
                "artifacts", "evaluations", "memory_entries", "reports"}
    assert expected.issubset(set(tables))


@pytest.mark.asyncio
async def test_apply_migrations_idempotent(tmp_path):
    db_path = str(tmp_path / "test.db")
    await apply_migrations(db_path)
    await apply_migrations(db_path)  # Should not raise

    async with aiosqlite.connect(db_path) as db:
        async with db.execute("SELECT COUNT(*) FROM schema_version") as cursor:
            count = (await cursor.fetchone())[0]
    assert count >= 1


@pytest.mark.asyncio
async def test_foreign_key_enforcement(tmp_path):
    db_path = str(tmp_path / "test.db")
    await apply_migrations(db_path)

    async with aiosqlite.connect(db_path) as db:
        await db.execute("PRAGMA foreign_keys=ON")
        with pytest.raises(Exception):
            await db.execute(
                "INSERT INTO runs (id, user_id, objective, config_snapshot) VALUES (?, ?, ?, ?)",
                ("r1", "nonexistent-user", "test", "{}"),
            )
            await db.commit()
