"""Rich-based output formatters."""

from __future__ import annotations

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.text import Text
from rich import box

from ..db.models import Run, Branch, Report

console = Console()


def print_run_table(runs: list[Run]) -> None:
    table = Table(title="AutoBuilder Runs", box=box.ROUNDED, show_lines=True)
    table.add_column("ID", style="dim", max_width=26)
    table.add_column("Objective", max_width=50)
    table.add_column("Status", min_width=10)
    table.add_column("Created", min_width=20)

    STATUS_STYLES = {
        "pending": "yellow",
        "running": "blue bold",
        "completed": "green bold",
        "failed": "red bold",
        "cancelled": "dim",
    }

    for run in runs:
        status_style = STATUS_STYLES.get(run.status, "white")
        table.add_row(
            run.id,
            run.objective[:50],
            Text(run.status, style=status_style),
            run.created_at[:19] if run.created_at else "",
        )
    console.print(table)


def print_run_detail(run: Run, branches: list[Branch]) -> None:
    info = (
        f"[bold]ID:[/bold] {run.id}\n"
        f"[bold]Status:[/bold] {run.status}\n"
        f"[bold]Objective:[/bold] {run.objective}\n"
        f"[bold]Created:[/bold] {run.created_at}\n"
    )
    if run.error_message:
        info += f"[bold red]Error:[/bold red] {run.error_message}\n"
    if run.winner_branch_id:
        info += f"[bold green]Winner:[/bold green] {run.winner_branch_id}\n"

    console.print(Panel(info, title="Run Details", border_style="blue"))

    if branches:
        btable = Table(title="Branches", box=box.SIMPLE)
        btable.add_column("ID", style="dim", max_width=26)
        btable.add_column("Label")
        btable.add_column("Summary", max_width=40)
        btable.add_column("Initial Score")
        btable.add_column("Final Score")
        btable.add_column("Status")
        for b in branches:
            btable.add_row(
                b.id,
                b.label,
                b.strategy_summary[:40],
                f"{b.initial_score:.2f}",
                f"{b.final_score:.2f}" if b.final_score is not None else "-",
                b.status,
            )
        console.print(btable)
    else:
        console.print("[dim]No branches yet.[/dim]")


def print_report(report: Report) -> None:
    console.print(Panel(report.full_markdown or report.summary, title="AutoBuilder Report"))
