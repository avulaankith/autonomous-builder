"""Test runner tool — runs pytest in a branch directory."""

from __future__ import annotations

import sys
from pathlib import Path

from ...utils.sandbox import safe_run_subprocess


def run_tests(branch_dir: str, timeout: int = 60) -> dict:
    """Run pytest and return structured results."""
    result = safe_run_subprocess(
        [sys.executable, "-m", "pytest", "--tb=short", "-q"],
        cwd=Path(branch_dir),
        timeout=timeout,
    )
    return {
        "returncode": result.returncode,
        "stdout": result.stdout[:2000],
        "stderr": result.stderr[:500],
        "timed_out": result.timed_out,
    }
