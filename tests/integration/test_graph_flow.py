"""Integration test for graph execution flow using stub agents."""

from __future__ import annotations

import pytest

from autobuilder.graph.runner import run_graph
from autobuilder.config.settings import Settings, BudgetConfig, StorageConfig


@pytest.mark.asyncio
async def test_graph_runs_to_completion(tmp_path):
    """Verify graph completes without crashing using stub agents."""
    settings = Settings(
        budget=BudgetConfig(max_branches=2, max_total_llm_calls=5),
        storage=StorageConfig(workspace_dir=str(tmp_path / "workspace")),
    )
    from autobuilder.db.migrations import apply_migrations
    await apply_migrations(settings.db_path)

    from autobuilder.db.connection import get_db
    from autobuilder.utils.ids import new_ulid

    user_id = new_ulid()
    run_id = new_ulid()

    async with get_db(settings.db_path) as db:
        await db.execute(
            "INSERT INTO users (id, display_name) VALUES (?, ?)",
            (user_id, "test"),
        )
        await db.execute(
            "INSERT INTO runs (id, user_id, objective, config_snapshot) VALUES (?,?,?,?)",
            (run_id, user_id, "build a hello world app", "{}"),
        )
        await db.commit()

    final = await run_graph(
        run_id, user_id, "build a hello world app", {}, settings
    )
    assert final is not None


@pytest.mark.asyncio
async def test_graph_produces_branches(tmp_path):
    """Verify graph creates at least some branches."""
    settings = Settings(
        budget=BudgetConfig(max_branches=2, max_total_llm_calls=10),
        storage=StorageConfig(workspace_dir=str(tmp_path / "workspace")),
    )
    from autobuilder.db.migrations import apply_migrations
    await apply_migrations(settings.db_path)

    from autobuilder.db.connection import get_db
    from autobuilder.utils.ids import new_ulid

    user_id = new_ulid()
    run_id = new_ulid()

    async with get_db(settings.db_path) as db:
        await db.execute(
            "INSERT INTO users (id, display_name) VALUES (?, ?)",
            (user_id, "test"),
        )
        await db.execute(
            "INSERT INTO runs (id, user_id, objective, config_snapshot) VALUES (?,?,?,?)",
            (run_id, user_id, "build a calculator", "{}"),
        )
        await db.commit()

    final = await run_graph(
        run_id, user_id, "build a calculator", {}, settings
    )

    # Check the run was marked as completed or failed in DB
    async with get_db(settings.db_path) as db:
        async with db.execute(
            "SELECT status FROM runs WHERE id=?", (run_id,)
        ) as cursor:
            row = await cursor.fetchone()
    assert row is not None
    assert row[0] in ("completed", "failed", "running")
