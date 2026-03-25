"""Code quality metric: ruff linting."""

from __future__ import annotations

import sys
from pathlib import Path

from ...utils.sandbox import safe_run_subprocess


def ruff_quality_score(branch_dir: str, timeout: int = 30) -> float:
    """Run ruff and return quality score 0.0-1.0 based on violation count."""
    result = safe_run_subprocess(
        [sys.executable, "-m", "ruff", "check", ".", "--output-format=json"],
        cwd=Path(branch_dir),
        timeout=timeout,
    )
    if result.timed_out or result.returncode < 0:
        return 0.5  # Unknown

    # Count violations from JSON output
    try:
        import json
        violations = json.loads(result.stdout)
        count = len(violations)
    except Exception:
        # Fall back to line count
        count = result.stdout.count("\n") if result.stdout.strip() else 0

    # Normalize: 0 violations = 1.0, 10+ violations = 0.2
    score = max(0.2, 1.0 - (count * 0.08))
    return round(score, 2)
