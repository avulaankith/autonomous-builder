"""Database migration runner."""

from __future__ import annotations

import asyncio
from pathlib import Path

import aiosqlite
import structlog

log = structlog.get_logger()

SCHEMA_FILE = Path(__file__).parent / "schema.sql"
SCHEMA_VERSION = 1


async def apply_migrations(db_path: str) -> None:
    """Create all tables if they don't exist. Idempotent."""
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    schema_sql = SCHEMA_FILE.read_text()

    async with aiosqlite.connect(db_path) as db:
        await db.executescript(schema_sql)

        # Check/insert version
        async with db.execute("SELECT version FROM schema_version ORDER BY version DESC LIMIT 1") as cursor:
            row = await cursor.fetchone()

        if row is None:
            await db.execute(
                "INSERT INTO schema_version (version) VALUES (?)", (SCHEMA_VERSION,)
            )
            await db.commit()
            log.info("database.migrations.applied", version=SCHEMA_VERSION, db_path=db_path)
        else:
            log.debug("database.migrations.already_current", version=row[0], db_path=db_path)


def apply_migrations_sync(db_path: str) -> None:
    """Synchronous wrapper for apply_migrations."""
    asyncio.run(apply_migrations(db_path))
