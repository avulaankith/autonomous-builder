"""Branch scoring logic."""

from __future__ import annotations

import structlog

log = structlog.get_logger()


class BranchScorer:
    """Scores strategy candidates before building."""

    LABEL_WEIGHTS = {
        "safe": 0.70,
        "fast": 0.75,
        "ambitious": 0.60,
        "weird": 0.45,
        "hybrid": 0.65,
    }

    COMPLEXITY_WEIGHTS = {
        "very_low": 0.90,
        "low": 0.75,
        "medium": 0.55,
        "high": 0.35,
        "very_high": 0.20,
    }

    def score(self, strategy: dict, memory_bonus: float = 0.0) -> float:
        """Score a strategy dict and return float 0.0-1.0 (sync, no LLM)."""
        label = strategy.get("label", "safe")
        complexity = strategy.get("estimated_complexity", "medium")
        risks = strategy.get("risks", [])
        eval_criteria = strategy.get("eval_criteria", [])

        label_score = self.LABEL_WEIGHTS.get(label, 0.5)
        feasibility_score = self.COMPLEXITY_WEIGHTS.get(complexity, 0.5)
        alignment_score = 0.7  # heuristic default — upgraded to LLM in score_async
        risk_inverse = max(0.2, 1.0 - len(risks) * 0.1)
        # More eval criteria = more thoughtful strategy
        criteria_bonus = min(0.2, len(eval_criteria) * 0.05)

        score = (
            0.30 * alignment_score
            + 0.25 * feasibility_score
            + 0.20 * label_score
            + 0.15 * risk_inverse
            + 0.10 * memory_bonus
        ) + criteria_bonus * 0.1

        return round(min(1.0, score), 4)

    async def score_async(
        self,
        strategy: dict,
        objective: str,
        memory_bonus: float = 0.0,
    ) -> float:
        """Use LLM to score alignment and feasibility (works with any provider)."""
        try:
            from ..utils.llm import get_fast_llm
            llm = get_fast_llm()

            strategy_summary = strategy.get("summary", str(strategy))[:300]
            strategy_label = strategy.get("label", "safe")
            risks = strategy.get("risks", [])

            prompt = (
                f"Rate this software strategy on two dimensions for the objective below.\n"
                f"Objective: {objective}\n"
                f"Strategy ({strategy_label}): {strategy_summary}\n\n"
                f"Respond with EXACTLY two lines:\n"
                f"alignment: <0.0-1.0>\n"
                f"feasibility: <0.0-1.0>\n"
                f"No other text."
            )
            resp = await llm.ainvoke(prompt)
            text = resp.content.strip()

            alignment = 0.7
            feasibility = 0.55
            for line in text.splitlines():
                if line.startswith("alignment:"):
                    alignment = _parse_float(line.split(":", 1)[1].strip(), 0.7)
                elif line.startswith("feasibility:"):
                    feasibility = _parse_float(line.split(":", 1)[1].strip(), 0.55)

            label_score = self.LABEL_WEIGHTS.get(strategy_label, 0.5)
            risk_inverse = max(0.2, 1.0 - len(risks) * 0.1)
            eval_criteria = strategy.get("eval_criteria", [])
            criteria_bonus = min(0.2, len(eval_criteria) * 0.05)

            score = (
                0.30 * alignment
                + 0.25 * feasibility
                + 0.20 * label_score
                + 0.15 * risk_inverse
                + 0.10 * memory_bonus
            ) + criteria_bonus * 0.1

            return round(min(1.0, score), 4)

        except Exception as exc:
            log.warning("scorer.llm_error", error=str(exc)[:80])
            return self.score(strategy, memory_bonus=memory_bonus)


def _parse_float(text: str, default: float) -> float:
    try:
        return max(0.0, min(1.0, float(str(text).strip())))
    except (ValueError, TypeError):
        return default
