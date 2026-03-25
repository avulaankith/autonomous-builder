"""Branch pruning logic."""

from __future__ import annotations

from ..config.settings import Settings


def should_prune_initial(score: float, settings: Settings) -> bool:
    """Return True if a strategy should be pruned before building."""
    return score < settings.budget.min_score_to_proceed


def should_prune_post_eval(
    final_score: float,
    critique_recommendation: str = "continue",
    iterations_used: int = 0,
    settings: Settings | None = None,
) -> tuple[bool, str]:
    """Return (should_prune, reason) after evaluation."""
    if final_score < 0.20:
        return True, f"score_too_low:{final_score:.2f}"
    if critique_recommendation == "terminate":
        return True, "critic_terminated"
    if settings and iterations_used >= settings.budget.max_iterations_per_branch:
        return True, "max_iterations_reached"
    return False, ""
