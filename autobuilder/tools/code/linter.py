"""Linter tool — runs ruff in a branch directory."""

from __future__ import annotations

import sys
from pathlib import Path

from ...utils.sandbox import safe_run_subprocess


def run_linter(branch_dir: str, timeout: int = 30) -> dict:
    """Run ruff check and return violation count and details."""
    result = safe_run_subprocess(
        [sys.executable, "-m", "ruff", "check", ".", "--output-format=concise"],
        cwd=Path(branch_dir),
        timeout=timeout,
    )
    lines = [line for line in result.stdout.splitlines() if line.strip() and not line.startswith("Found")]
    return {
        "returncode": result.returncode,
        "violations": lines,
        "count": len(lines),
        "timed_out": result.timed_out,
    }
