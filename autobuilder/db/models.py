"""Python dataclasses representing database rows."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass
class User:
    id: str
    display_name: str
    created_at: str = ""

    @classmethod
    def from_row(cls, row: tuple) -> "User":
        return cls(id=row[0], display_name=row[1], created_at=row[2] or "")


@dataclass
class Preference:
    id: str
    user_id: str
    key: str
    value: Any
    updated_at: str = ""

    @property
    def parsed_value(self) -> Any:
        return json.loads(self.value) if isinstance(self.value, str) else self.value

    @classmethod
    def from_row(cls, row: tuple) -> "Preference":
        return cls(id=row[0], user_id=row[1], key=row[2], value=row[3], updated_at=row[4] or "")


@dataclass
class Run:
    id: str
    user_id: str
    objective: str
    constraints: dict = field(default_factory=dict)
    status: str = "pending"
    config_snapshot: dict = field(default_factory=dict)
    winner_branch_id: str | None = None
    started_at: str | None = None
    completed_at: str | None = None
    created_at: str = ""
    error_message: str | None = None

    @classmethod
    def from_row(cls, row: tuple) -> "Run":
        return cls(
            id=row[0],
            user_id=row[1],
            objective=row[2],
            constraints=json.loads(row[3] or "{}"),
            status=row[4],
            config_snapshot=json.loads(row[5] or "{}"),
            winner_branch_id=row[6],
            started_at=row[7],
            completed_at=row[8],
            created_at=row[9] or "",
            error_message=row[10],
        )


@dataclass
class Branch:
    id: str
    run_id: str
    label: str
    strategy_summary: str
    strategy_details: dict = field(default_factory=dict)
    initial_score: float = 0.0
    final_score: float | None = None
    status: str = "pending"
    prune_reason: str | None = None
    created_at: str = ""

    @classmethod
    def from_row(cls, row: tuple) -> "Branch":
        return cls(
            id=row[0],
            run_id=row[1],
            label=row[2],
            strategy_summary=row[3],
            strategy_details=json.loads(row[4] or "{}"),
            initial_score=row[5] or 0.0,
            final_score=row[6],
            status=row[7],
            prune_reason=row[8],
            created_at=row[9] or "",
        )


@dataclass
class Task:
    id: str
    run_id: str
    branch_id: str | None
    agent: str
    phase: str
    status: str = "pending"
    input_snapshot: dict | None = None
    output_snapshot: dict | None = None
    started_at: str | None = None
    completed_at: str | None = None
    error: str | None = None
    llm_calls_used: int = 0

    @classmethod
    def from_row(cls, row: tuple) -> "Task":
        return cls(
            id=row[0],
            run_id=row[1],
            branch_id=row[2],
            agent=row[3],
            phase=row[4],
            status=row[5],
            input_snapshot=json.loads(row[6]) if row[6] else None,
            output_snapshot=json.loads(row[7]) if row[7] else None,
            started_at=row[8],
            completed_at=row[9],
            error=row[10],
            llm_calls_used=row[11] or 0,
        )


@dataclass
class Artifact:
    id: str
    branch_id: str
    run_id: str
    kind: str
    path: str
    content_hash: str | None = None
    created_at: str = ""

    @classmethod
    def from_row(cls, row: tuple) -> "Artifact":
        return cls(
            id=row[0], branch_id=row[1], run_id=row[2],
            kind=row[3], path=row[4], content_hash=row[5],
            created_at=row[6] or "",
        )


@dataclass
class Evaluation:
    id: str
    branch_id: str
    run_id: str
    metric: str
    score: float
    details: dict = field(default_factory=dict)
    evaluated_at: str = ""

    @classmethod
    def from_row(cls, row: tuple) -> "Evaluation":
        return cls(
            id=row[0], branch_id=row[1], run_id=row[2],
            metric=row[3], score=row[4],
            details=json.loads(row[5] or "{}"),
            evaluated_at=row[6] or "",
        )


@dataclass
class MemoryEntry:
    id: str
    user_id: str
    entry_type: str
    content: dict
    tags: list[str] = field(default_factory=list)
    source_run_id: str | None = None
    created_at: str = ""
    relevance_score: float = 1.0

    @classmethod
    def from_row(cls, row: tuple) -> "MemoryEntry":
        return cls(
            id=row[0], user_id=row[1], entry_type=row[2],
            content=json.loads(row[3] or "{}"),
            tags=json.loads(row[4] or "[]"),
            source_run_id=row[5],
            created_at=row[6] or "",
            relevance_score=row[7] or 1.0,
        )


@dataclass
class Report:
    id: str
    run_id: str
    winner_branch_id: str | None
    recommendation: str
    summary: str
    what_worked: list[str] = field(default_factory=list)
    what_failed: list[str] = field(default_factory=list)
    next_steps: list[str] = field(default_factory=list)
    full_markdown: str = ""
    generated_at: str = ""

    @classmethod
    def from_row(cls, row: tuple) -> "Report":
        return cls(
            id=row[0], run_id=row[1], winner_branch_id=row[2],
            recommendation=row[3], summary=row[4],
            what_worked=json.loads(row[5] or "[]"),
            what_failed=json.loads(row[6] or "[]"),
            next_steps=json.loads(row[7] or "[]"),
            full_markdown=row[8] or "",
            generated_at=row[9] or "",
        )
