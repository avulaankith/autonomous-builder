"""Report generator agent — builds final report from graph state."""

from __future__ import annotations

from typing import Any

import structlog

from .base import BaseAgent
from ..graph.state import GraphState

log = structlog.get_logger()


class ReportGeneratorAgent(BaseAgent):
    name = "report_generator"

    async def run(self, state: GraphState) -> dict[str, Any]:
        run_id = state.get("run_id", "")
        objective = state.get("objective", "")
        log.info("report_generator.start", run_id=run_id)

        branches = state.get("branches", {})
        done_branches = {bid: b for bid, b in branches.items() if b.get("status") == "done"}
        pruned_branches = {bid: b for bid, b in branches.items() if b.get("status") == "pruned"}

        # Find winner: highest-scoring done branch
        winner_id = None
        best_score = -1.0
        for bid, b in done_branches.items():
            if b.get("score", 0) > best_score:
                best_score = b["score"]
                winner_id = bid

        winner = done_branches.get(winner_id) if winner_id else None

        # Collect critic feedback
        what_worked = []
        for b in done_branches.values():
            what_worked.append(b.get("strategy_summary", ""))

        what_failed = []
        for b in pruned_branches.values():
            failure_modes = b.get("critique", [])
            failure_str = b.get("strategy_summary", "")
            if failure_modes:
                failure_str += f" (issues: {'; '.join(failure_modes[:2])})"
            what_failed.append(failure_str)

        # Collect lessons from memory (best effort)
        lessons: list[str] = []
        try:
            from ..config.loader import load_settings
            from ..memory.retriever import MemoryRetriever
            from ..agents.research import _extract_domain_tags
            settings = load_settings()
            user_id = state.get("user_id", "")
            if user_id:
                retriever = MemoryRetriever(db_path=settings.db_path, user_id=user_id)
                domain_tags = _extract_domain_tags(objective)
                entries = await retriever.query(domain_tags, limit=5)
                for entry in entries:
                    if entry.entry_type == "lesson":
                        lessons.append(entry.content.get("lesson", ""))
        except Exception as exc:
            log.debug("report_generator.memory_error", error=str(exc))

        next_steps = [
            "Review generated artifacts in workspace/runs/",
            "Run tests manually for the winning branch",
            "Extend the winning approach based on critic feedback",
        ]

        report = {
            "winner_branch_id": winner_id,
            "recommendation": (
                f"Use the {winner.get('label', 'winning')} branch approach: "
                f"{winner.get('strategy_summary', '')}"
                if winner else "No clear winner identified."
            ),
            "summary": f"Completed run for: {objective}",
            "what_worked": what_worked,
            "what_failed": what_failed,
            "lessons_learned": lessons,
            "next_steps": next_steps,
            "scores": {
                bid: b.get("score", 0.0) for bid, b in branches.items()
            },
        }

        # Write report to DB and file (best effort)
        await self._save_report(run_id, winner_id, winner, report, objective, what_worked, what_failed, next_steps)

        return {
            "final_report": report,
            "winner_branch_id": winner_id,
            "current_phase": "done",
        }

    async def _save_report(
        self,
        run_id: str,
        winner_id: str | None,
        winner: dict | None,
        report: dict,
        objective: str,
        what_worked: list[str],
        what_failed: list[str],
        next_steps: list[str],
    ) -> None:
        if not run_id:
            return
        try:
            from ..config.loader import load_settings
            settings = load_settings()
            from ..db.connection import get_db
            from ..db.repositories.reports import ReportRepository
            async with get_db(settings.db_path) as db:
                repo = ReportRepository(db)
                await repo.create(
                    run_id=run_id,
                    recommendation=report["recommendation"],
                    summary=report["summary"],
                    full_markdown=self._build_markdown(report, objective),
                    winner_branch_id=winner_id,
                    what_worked=what_worked,
                    what_failed=what_failed,
                    next_steps=next_steps,
                )
        except Exception as exc:
            log.warning("report_generator.db_error", error=str(exc))

    def _build_markdown(self, report: dict, objective: str) -> str:
        winner_id = report.get("winner_branch_id")
        scores = report.get("scores", {})

        lines = [
            "# AutoBuilder Report",
            "",
            f"**Objective:** {objective}",
            "",
            f"**Recommendation:** {report.get('recommendation', '')}",
            "",
            "## Branch Scores",
            "",
        ]

        if scores:
            for bid, score in sorted(scores.items(), key=lambda x: x[1], reverse=True):
                marker = " ← WINNER" if bid == winner_id else ""
                lines.append(f"- `{bid}`: {score:.3f}{marker}")
        else:
            lines.append("- No scores recorded")

        lines += ["", "## What Worked"]
        for item in report.get("what_worked", []):
            lines.append(f"- {item}")
        if not report.get("what_worked"):
            lines.append("- No branches completed successfully")

        lines += ["", "## What Failed"]
        for item in report.get("what_failed", []):
            lines.append(f"- {item}")
        if not report.get("what_failed"):
            lines.append("- No branches were pruned")

        lines += ["", "## Lessons Learned"]
        for lesson in report.get("lessons_learned", []):
            if lesson:
                lines.append(f"- {lesson}")
        if not report.get("lessons_learned"):
            lines.append("- First run — no prior lessons")

        lines += [
            "",
            "## Next Steps",
            "",
            "```bash",
            "# Navigate to the winning branch artifacts:",
        ]
        if winner_id:
            lines.append(f"ls workspace/runs/*/{{winner_id}}/")
            lines.append(f"cd workspace/runs/*/{winner_id}/")
            lines.append(f"pip install -r requirements.txt")
            lines.append(f"python main.py")
            lines.append(f"pytest -v")
        lines += ["```", ""]

        for step in report.get("next_steps", []):
            lines.append(f"- {step}")

        return "\n".join(lines)
