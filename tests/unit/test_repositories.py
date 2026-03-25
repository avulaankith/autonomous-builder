"""Tests for database repositories."""

from __future__ import annotations

import pytest
from autobuilder.db.repositories import RunRepository, BranchRepository, EvaluationRepository, MemoryRepository
from autobuilder.utils.ids import new_ulid


@pytest.mark.asyncio
async def test_run_create_and_get(db):
    user_id = new_ulid()
    await db.execute("INSERT INTO users (id, display_name) VALUES (?, ?)", (user_id, "test"))
    await db.commit()

    repo = RunRepository(db)
    run = await repo.create(
        user_id=user_id,
        objective="Build a test app",
        constraints={"lang": "python"},
    )
    assert run.id
    assert run.objective == "Build a test app"
    assert run.status == "pending"
    assert run.constraints == {"lang": "python"}

    fetched = await repo.get(run.id)
    assert fetched.id == run.id
    assert fetched.objective == run.objective


@pytest.mark.asyncio
async def test_run_update_status(db):
    user_id = new_ulid()
    await db.execute("INSERT INTO users (id, display_name) VALUES (?, ?)", (user_id, "test"))
    await db.commit()

    repo = RunRepository(db)
    run = await repo.create(user_id=user_id, objective="test")
    await repo.update_status(run.id, "running")
    updated = await repo.get(run.id)
    assert updated.status == "running"
    assert updated.started_at is not None


@pytest.mark.asyncio
async def test_run_list(db):
    user_id = new_ulid()
    await db.execute("INSERT INTO users (id, display_name) VALUES (?, ?)", (user_id, "test"))
    await db.commit()

    repo = RunRepository(db)
    for i in range(3):
        await repo.create(user_id=user_id, objective=f"Objective {i}")

    runs = await repo.list(user_id=user_id)
    assert len(runs) == 3


@pytest.mark.asyncio
async def test_branch_create_and_score(db):
    user_id = new_ulid()
    await db.execute("INSERT INTO users (id, display_name) VALUES (?, ?)", (user_id, "test"))
    await db.commit()

    run_repo = RunRepository(db)
    run = await run_repo.create(user_id=user_id, objective="test")

    branch_repo = BranchRepository(db)
    branch = await branch_repo.create(
        run_id=run.id,
        label="safe",
        strategy_summary="Use stable libraries",
        strategy_details={"assumptions": ["python available"]},
        initial_score=0.72,
    )
    assert branch.id
    assert branch.label == "safe"
    assert branch.initial_score == 0.72

    await branch_repo.update_score(branch.id, 0.85)
    updated = await branch_repo.get(branch.id)
    assert updated.final_score == 0.85


@pytest.mark.asyncio
async def test_evaluation_create_and_get_scores(db):
    user_id = new_ulid()
    await db.execute("INSERT INTO users (id, display_name) VALUES (?, ?)", (user_id, "test"))
    await db.commit()

    run_repo = RunRepository(db)
    run = await run_repo.create(user_id=user_id, objective="test")

    branch_repo = BranchRepository(db)
    branch = await branch_repo.create(run_id=run.id, label="fast", strategy_summary="quick")

    eval_repo = EvaluationRepository(db)
    await eval_repo.create(branch.id, run.id, "functional", 0.80)
    await eval_repo.create(branch.id, run.id, "quality", 0.90)
    await eval_repo.create(branch.id, run.id, "alignment", 0.75)

    scores = await eval_repo.get_scores(branch.id)
    assert scores["functional"] == 0.80
    assert scores["quality"] == 0.90
    assert scores["alignment"] == 0.75


@pytest.mark.asyncio
async def test_memory_create_and_query(db):
    user_id = new_ulid()
    await db.execute("INSERT INTO users (id, display_name) VALUES (?, ?)", (user_id, "test"))
    await db.commit()

    repo = MemoryRepository(db)
    entry = await repo.create(
        user_id=user_id,
        entry_type="winning_pattern",
        content={"label": "fast", "domain": "cli_tool"},
        tags=["fast", "cli_tool"],
    )
    assert entry.id
    assert entry.entry_type == "winning_pattern"

    results = await repo.query_by_tags(user_id, ["cli_tool"])
    assert len(results) == 1
    assert results[0].id == entry.id
