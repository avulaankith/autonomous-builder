"""Tests for branch scoring."""

from autobuilder.scoring.scorer import BranchScorer
from autobuilder.scoring.pruner import should_prune_initial
from autobuilder.config.settings import Settings, BudgetConfig


def test_scorer_safe_label():
    scorer = BranchScorer()
    strategy = {"label": "safe", "estimated_complexity": "low"}
    score = scorer.score(strategy)
    assert 0.0 <= score <= 1.0


def test_scorer_fast_label_higher_than_weird():
    scorer = BranchScorer()
    fast = scorer.score({"label": "fast", "estimated_complexity": "very_low"})
    weird = scorer.score({"label": "weird", "estimated_complexity": "high"})
    assert fast > weird


def test_scorer_memory_bonus_increases_score():
    scorer = BranchScorer()
    strategy = {"label": "safe", "estimated_complexity": "medium"}
    base = scorer.score(strategy, memory_bonus=0.0)
    boosted = scorer.score(strategy, memory_bonus=1.0)
    assert boosted > base


def test_prune_initial_below_threshold():
    settings = Settings(budget=BudgetConfig(min_score_to_proceed=0.30))
    assert should_prune_initial(0.20, settings) is True
    assert should_prune_initial(0.35, settings) is False
