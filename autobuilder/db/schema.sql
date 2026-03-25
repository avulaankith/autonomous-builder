PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS schema_version (
    version     INTEGER NOT NULL,
    applied_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS users (
    id           TEXT PRIMARY KEY,
    display_name TEXT NOT NULL,
    created_at   TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS preferences (
    id         TEXT PRIMARY KEY,
    user_id    TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    key        TEXT NOT NULL,
    value      TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(user_id, key)
);

CREATE TABLE IF NOT EXISTS runs (
    id               TEXT PRIMARY KEY,
    user_id          TEXT NOT NULL REFERENCES users(id),
    objective        TEXT NOT NULL,
    constraints      TEXT NOT NULL DEFAULT '{}',
    status           TEXT NOT NULL DEFAULT 'pending',
    config_snapshot  TEXT NOT NULL DEFAULT '{}',
    winner_branch_id TEXT,
    started_at       TEXT,
    completed_at     TEXT,
    created_at       TEXT NOT NULL DEFAULT (datetime('now')),
    error_message    TEXT
);

CREATE TABLE IF NOT EXISTS branches (
    id               TEXT PRIMARY KEY,
    run_id           TEXT NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    label            TEXT NOT NULL,
    strategy_summary TEXT NOT NULL,
    strategy_details TEXT NOT NULL DEFAULT '{}',
    initial_score    REAL NOT NULL DEFAULT 0.0,
    final_score      REAL,
    status           TEXT NOT NULL DEFAULT 'pending',
    prune_reason     TEXT,
    created_at       TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS tasks (
    id               TEXT PRIMARY KEY,
    run_id           TEXT NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    branch_id        TEXT REFERENCES branches(id),
    agent            TEXT NOT NULL,
    phase            TEXT NOT NULL,
    status           TEXT NOT NULL DEFAULT 'pending',
    input_snapshot   TEXT,
    output_snapshot  TEXT,
    started_at       TEXT,
    completed_at     TEXT,
    error            TEXT,
    llm_calls_used   INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS artifacts (
    id           TEXT PRIMARY KEY,
    branch_id    TEXT NOT NULL REFERENCES branches(id) ON DELETE CASCADE,
    run_id       TEXT NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    kind         TEXT NOT NULL,
    path         TEXT NOT NULL,
    content_hash TEXT,
    created_at   TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS evaluations (
    id           TEXT PRIMARY KEY,
    branch_id    TEXT NOT NULL REFERENCES branches(id) ON DELETE CASCADE,
    run_id       TEXT NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    metric       TEXT NOT NULL,
    score        REAL NOT NULL,
    details      TEXT,
    evaluated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS memory_entries (
    id              TEXT PRIMARY KEY,
    user_id         TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    entry_type      TEXT NOT NULL,
    content         TEXT NOT NULL,
    tags            TEXT NOT NULL DEFAULT '[]',
    source_run_id   TEXT REFERENCES runs(id),
    created_at      TEXT NOT NULL DEFAULT (datetime('now')),
    relevance_score REAL NOT NULL DEFAULT 1.0
);

CREATE TABLE IF NOT EXISTS reports (
    id               TEXT PRIMARY KEY,
    run_id           TEXT NOT NULL REFERENCES runs(id) ON DELETE CASCADE UNIQUE,
    winner_branch_id TEXT REFERENCES branches(id),
    recommendation   TEXT NOT NULL,
    summary          TEXT NOT NULL,
    what_worked      TEXT NOT NULL DEFAULT '[]',
    what_failed      TEXT NOT NULL DEFAULT '[]',
    next_steps       TEXT NOT NULL DEFAULT '[]',
    full_markdown    TEXT NOT NULL,
    generated_at     TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_runs_user_id ON runs(user_id);
CREATE INDEX IF NOT EXISTS idx_runs_status ON runs(status);
CREATE INDEX IF NOT EXISTS idx_branches_run_id ON branches(run_id);
CREATE INDEX IF NOT EXISTS idx_tasks_run_id ON tasks(run_id);
CREATE INDEX IF NOT EXISTS idx_evaluations_branch_id ON evaluations(branch_id);
CREATE INDEX IF NOT EXISTS idx_memory_entries_user_id ON memory_entries(user_id);
