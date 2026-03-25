"""AutoBuilder CLI application."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console

from ..config.loader import load_settings
from ..db.connection import get_db
from ..db.migrations import apply_migrations
from ..db.repositories import RunRepository, BranchRepository, MemoryRepository, ReportRepository
from ..graph.runner import run_graph
from ..utils.ids import new_ulid
from ..utils.logging import setup_logging, init_langsmith_tracing
from .formatters import console, print_run_table, print_run_detail, print_report

app = typer.Typer(
    name="autobuilder",
    help="Autonomous experimentation and software-building system",
    no_args_is_help=True,
)
run_app = typer.Typer(help="Manage runs")
memory_app = typer.Typer(help="Inspect memory")
app.add_typer(run_app, name="run")
app.add_typer(memory_app, name="memory")


def _ensure_db(settings) -> None:
    """Apply migrations synchronously before any DB operation."""
    asyncio.run(apply_migrations(settings.db_path))


def _ensure_default_user(settings) -> str:
    """Ensure a default user exists, return user_id."""
    async def _inner():
        async with get_db(settings.db_path) as db:
            async with db.execute("SELECT id FROM users LIMIT 1") as cur:
                row = await cur.fetchone()
            if row:
                return row[0]
            user_id = new_ulid()
            await db.execute(
                "INSERT INTO users (id, display_name) VALUES (?, ?)",
                (user_id, "default"),
            )
            await db.commit()
            return user_id
    return asyncio.run(_inner())


@run_app.command("submit")
def run_submit(
    objective: str = typer.Option(..., "--objective", "-o", help="What to build"),
    constraints: str = typer.Option("{}", "--constraints", "-c", help="JSON constraints"),
    async_run: bool = typer.Option(False, "--async", help="Fire and forget (background)"),
    log_level: str = typer.Option("INFO", "--log-level"),
):
    """Submit a new AutoBuilder run."""
    setup_logging(log_level)
    settings = load_settings()
    init_langsmith_tracing(settings.tracing.project, settings.tracing.enabled)
    _ensure_db(settings)

    try:
        constraints_dict = json.loads(constraints)
    except json.JSONDecodeError:
        console.print("[red]Error: --constraints must be valid JSON[/red]")
        raise typer.Exit(1)

    user_id = _ensure_default_user(settings)

    async def _create_and_run():
        async with get_db(settings.db_path) as db:
            repo = RunRepository(db)
            run = await repo.create(
                user_id=user_id,
                objective=objective,
                constraints=constraints_dict,
                config_snapshot=settings.model_dump(),
            )
            await repo.update_status(run.id, "running")

        run_id = run.id
        console.print(f"[green]Run created:[/green] {run_id}")
        console.print(f"[dim]Objective:[/dim] {objective}")

        if async_run:
            console.print("[blue]Running in async mode. Check status with: autobuilder run show[/blue]")
            # In real async mode, this would be a background process
            # For V1 we still run synchronously but indicate async intent

        try:
            await run_graph(run_id, user_id, objective, constraints_dict, settings)
            async with get_db(settings.db_path) as db:
                repo = RunRepository(db)
                await repo.update_status(run_id, "completed")
            console.print(f"[green]Run completed:[/green] {run_id}")
            console.print(f"View results: autobuilder run show {run_id}")
            console.print(f"View report:  autobuilder run report {run_id}")
        except Exception as e:
            async with get_db(settings.db_path) as db:
                repo = RunRepository(db)
                await repo.update_status(run_id, "failed", error_message=str(e))
            console.print(f"[red]Run failed:[/red] {e}")
            raise typer.Exit(1)

    asyncio.run(_create_and_run())


@run_app.command("list")
def run_list(
    status: Optional[str] = typer.Option(None, "--status", "-s", help="Filter by status"),
    limit: int = typer.Option(20, "--limit", "-n"),
):
    """List AutoBuilder runs."""
    settings = load_settings()
    _ensure_db(settings)
    user_id = _ensure_default_user(settings)

    async def _list():
        async with get_db(settings.db_path) as db:
            repo = RunRepository(db)
            runs = await repo.list(user_id=user_id, status=status, limit=limit)
        return runs

    runs = asyncio.run(_list())
    if not runs:
        console.print("[dim]No runs found.[/dim]")
    else:
        print_run_table(runs)


@run_app.command("show")
def run_show(run_id: str = typer.Argument(..., help="Run ID")):
    """Show details for a specific run."""
    settings = load_settings()
    _ensure_db(settings)

    async def _show():
        async with get_db(settings.db_path) as db:
            run_repo = RunRepository(db)
            branch_repo = BranchRepository(db)
            run = await run_repo.get(run_id)
            branches = await branch_repo.list_by_run(run_id) if run else []
        return run, branches

    run, branches = asyncio.run(_show())
    if not run:
        console.print(f"[red]Run not found:[/red] {run_id}")
        raise typer.Exit(1)
    print_run_detail(run, branches)


@run_app.command("report")
def run_report(run_id: str = typer.Argument(..., help="Run ID")):
    """Print the final report for a completed run."""
    settings = load_settings()
    _ensure_db(settings)

    async def _get_report():
        async with get_db(settings.db_path) as db:
            repo = ReportRepository(db)
            return await repo.get_by_run(run_id)

    report = asyncio.run(_get_report())
    if not report:
        console.print(f"[yellow]No report yet for run:[/yellow] {run_id}")
        raise typer.Exit(1)
    print_report(report)


@run_app.command("cancel")
def run_cancel(run_id: str = typer.Argument(..., help="Run ID")):
    """Cancel a pending or running run."""
    settings = load_settings()
    _ensure_db(settings)

    async def _cancel():
        async with get_db(settings.db_path) as db:
            repo = RunRepository(db)
            run = await repo.get(run_id)
            if not run:
                return False
            if run.status not in ("pending", "running"):
                return None
            await repo.update_status(run_id, "cancelled")
            return True

    result = asyncio.run(_cancel())
    if result is None:
        console.print(f"[yellow]Run is not cancellable (status may be completed/failed)[/yellow]")
    elif result is False:
        console.print(f"[red]Run not found:[/red] {run_id}")
        raise typer.Exit(1)
    else:
        console.print(f"[green]Cancelled:[/green] {run_id}")


@memory_app.command("list")
def memory_list(
    tag: Optional[str] = typer.Option(None, "--tag", help="Filter by tag"),
    limit: int = typer.Option(20, "--limit"),
):
    """List memory entries."""
    settings = load_settings()
    _ensure_db(settings)
    user_id = _ensure_default_user(settings)

    async def _list():
        async with get_db(settings.db_path) as db:
            repo = MemoryRepository(db)
            if tag:
                return await repo.query_by_tags(user_id, [tag], limit=limit)
            return await repo.list_by_user(user_id, limit=limit)

    entries = asyncio.run(_list())
    if not entries:
        console.print("[dim]No memory entries.[/dim]")
        return

    from rich.table import Table
    t = Table(title="Memory Entries")
    t.add_column("ID", style="dim", max_width=26)
    t.add_column("Type")
    t.add_column("Tags")
    t.add_column("Score")
    t.add_column("Created")
    for e in entries:
        t.add_row(e.id, e.entry_type, ", ".join(e.tags), f"{e.relevance_score:.2f}", e.created_at[:19])
    console.print(t)


@app.command("config")
def config_show():
    """Show current resolved configuration."""
    settings = load_settings()
    console.print_json(settings.model_dump_json(indent=2))
