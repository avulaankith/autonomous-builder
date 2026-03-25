"""Report generator."""

from __future__ import annotations

from pathlib import Path

import structlog
from jinja2 import Environment, FileSystemLoader

from ..db.connection import get_db
from ..db.repositories.branches import BranchRepository
from ..db.repositories.evaluations import EvaluationRepository
from ..db.repositories.reports import ReportRepository
from ..db.repositories.runs import RunRepository

log = structlog.get_logger()

_TEMPLATE_DIR = Path(__file__).parent / "templates"


class ReportGenerator:
    def __init__(self, db_path: str, workspace_dir: str):
        self.db_path = db_path
        self.workspace_dir = workspace_dir
        self._env = Environment(loader=FileSystemLoader(str(_TEMPLATE_DIR)), autoescape=False)

    async def generate(self, run_id: str) -> str:
        """Generate and save a markdown report for a completed run. Returns markdown."""
        async with get_db(self.db_path) as db:
            run_repo = RunRepository(db)
            branch_repo = BranchRepository(db)
            eval_repo = EvaluationRepository(db)
            report_repo = ReportRepository(db)

            run = await run_repo.get(run_id)
            if not run:
                raise ValueError(f"Run not found: {run_id}")

            branches = await branch_repo.list_by_run(run_id)
            branch_scores = {}
            for b in branches:
                branch_scores[b.id] = await eval_repo.get_scores(b.id)

        # Find winner
        done_branches = [b for b in branches if b.status == "done"]
        winner = max(done_branches, key=lambda b: b.final_score or 0.0, default=None)

        what_worked = [b.strategy_summary for b in done_branches]
        what_failed = [f"{b.strategy_summary} ({b.prune_reason})" for b in branches if b.status == "pruned"]
        next_steps = [
            "Review generated artifacts in workspace/runs/",
            "Run tests manually for the winning branch",
            "Extend the winning approach based on critic feedback",
        ]

        try:
            template = self._env.get_template("report.md.j2")
            md = template.render(
                run=run,
                branches=branches,
                winner=winner,
                branch_scores=branch_scores,
                what_worked=what_worked,
                what_failed=what_failed,
                next_steps=next_steps,
            )
        except Exception:
            # Fallback to plain text if template fails
            md = f"# AutoBuilder Report\n\n**Run:** {run_id}\n\n**Objective:** {run.objective}\n\n"
            if winner:
                md += f"**Winner:** {winner.label} — {winner.strategy_summary}\n\n"
            md += f"**What worked:** {', '.join(what_worked)}\n\n"
            md += f"**What failed:** {', '.join(what_failed)}\n\n"

        # Save to file
        run_dir = Path(self.workspace_dir) / "runs" / run_id
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / "report.md").write_text(md)

        # Save to DB
        async with get_db(self.db_path) as db:
            repo = ReportRepository(db)
            await repo.create(
                run_id=run_id,
                recommendation=winner.strategy_summary if winner else "No clear winner.",
                summary=f"Completed run for: {run.objective}",
                full_markdown=md,
                winner_branch_id=winner.id if winner else None,
                what_worked=what_worked,
                what_failed=what_failed,
                next_steps=next_steps,
            )

        log.info("report.generated", run_id=run_id, winner=winner.id if winner else None)
        return md
