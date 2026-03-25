"""Evaluation runner — orchestrates all metrics for a branch."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import structlog

log = structlog.get_logger()


@dataclass
class EvalResult:
    branch_id: str
    scores: dict[str, float] = field(default_factory=dict)
    final_score: float = 0.0
    details: dict = field(default_factory=dict)


class EvaluationRunner:
    """Orchestrates running all evaluation metrics for a branch."""

    WEIGHTS = {
        "functional": 0.40,
        "alignment": 0.30,
        "quality": 0.20,
        "performance": 0.10,
    }

    async def run(self, branch_id: str, branch_dir: str, objective: str) -> EvalResult:
        """Run all metrics and return aggregated result."""
        branch_path = Path(branch_dir)
        details: dict = {}

        # Functional: pytest pass rate
        if branch_path.exists():
            try:
                from .metrics.functional import test_pass_rate
                functional = test_pass_rate(branch_dir)
                details["functional_detail"] = "ran pytest"
            except Exception as exc:
                log.warning("eval.functional.error", error=str(exc))
                functional = 0.5
                details["functional_detail"] = f"error: {exc}"
        else:
            functional = 0.0
            details["functional_detail"] = "branch_dir not found"

        # Quality: ruff score
        if branch_path.exists():
            try:
                from .metrics.quality import ruff_quality_score
                quality = ruff_quality_score(branch_dir)
                details["quality_detail"] = "ran ruff"
            except Exception as exc:
                log.warning("eval.quality.error", error=str(exc))
                quality = 0.5
                details["quality_detail"] = f"error: {exc}"
        else:
            quality = 0.0
            details["quality_detail"] = "branch_dir not found"

        # Alignment: LLM judge
        try:
            from .metrics.alignment import alignment_score
            # Build a code summary from main.py if it exists
            main_py = branch_path / "main.py"
            if main_py.exists():
                code_text = main_py.read_text(encoding="utf-8")[:1500]
            else:
                code_text = f"(no main.py found in {branch_dir})"
            alignment = await alignment_score(objective, code_text)
            details["alignment_detail"] = "llm_judge"
        except Exception as exc:
            log.warning("eval.alignment.error", error=str(exc))
            alignment = 0.5
            details["alignment_detail"] = f"error: {exc}"

        # Performance: default 0.5 in V1
        performance = 0.5
        details["performance_detail"] = "default_v1"

        scores = {
            "functional": round(functional, 4),
            "alignment": round(alignment, 4),
            "quality": round(quality, 4),
            "performance": performance,
        }
        final = sum(scores[m] * w for m, w in self.WEIGHTS.items())

        log.info(
            "eval.runner.complete",
            branch_id=branch_id,
            scores=scores,
            final=round(final, 4),
        )

        return EvalResult(
            branch_id=branch_id,
            scores=scores,
            final_score=round(final, 4),
            details=details,
        )
