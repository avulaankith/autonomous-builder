"""Shared test fixtures."""

from __future__ import annotations

import asyncio
import pytest
import pytest_asyncio

from autobuilder.config.settings import Settings, LLMConfig, BudgetConfig, ResearchConfig, EvaluationConfig, StorageConfig, TracingConfig
from autobuilder.db.migrations import apply_migrations
from autobuilder.db.connection import get_db


@pytest.fixture
def tmp_db_path(tmp_path) -> str:
    return str(tmp_path / "test.db")


@pytest.fixture
def settings(tmp_path) -> Settings:
    """Settings pointing to a temp workspace."""
    return Settings(
        llm=LLMConfig(),
        budget=BudgetConfig(max_branches=3, max_total_llm_calls=10),
        research=ResearchConfig(),
        evaluation=EvaluationConfig(),
        storage=StorageConfig(workspace_dir=str(tmp_path / "workspace")),
        tracing=TracingConfig(enabled=False),
    )


@pytest_asyncio.fixture
async def db(tmp_db_path):
    """Provide a migrated test database connection."""
    await apply_migrations(tmp_db_path)
    async with get_db(tmp_db_path) as conn:
        yield conn
