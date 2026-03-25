"""Stub metric calculators for initial scoring."""

from __future__ import annotations


def novelty_score(strategy: dict, past_winning_labels: list[str]) -> float:
    """Score novelty based on how different label is from past winners."""
    label = strategy.get("label", "safe")
    if not past_winning_labels:
        return 0.5
    if label not in past_winning_labels:
        return 0.8
    frequency = past_winning_labels.count(label) / len(past_winning_labels)
    return max(0.1, 1.0 - frequency)


def risk_inverse(risks: list[str]) -> float:
    """Invert risk score based on number of identified risks."""
    if not risks:
        return 0.8
    penalty = min(len(risks) * 0.1, 0.6)
    return round(1.0 - penalty, 2)
