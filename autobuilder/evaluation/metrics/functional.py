"""Functional metric: does the code run and pass tests?"""

from __future__ import annotations

import os
import sys
import shutil
import tempfile
from pathlib import Path

from ...utils.sandbox import safe_run_subprocess


def _install_requirements(branch_dir: Path, deps_dir: Path, timeout: int = 120) -> bool:
    """Install requirements.txt into deps_dir using pip. Returns True on success."""
    # Use absolute paths so they work regardless of subprocess cwd
    req_file = branch_dir.resolve() / "requirements.txt"
    deps_dir_abs = deps_dir.resolve()

    if not req_file.exists():
        return False
    content = req_file.read_text(encoding="utf-8").strip()
    if not content:
        return False

    deps_dir_abs.mkdir(parents=True, exist_ok=True)
    result = safe_run_subprocess(
        [
            sys.executable, "-m", "pip", "install",
            "-r", str(req_file),
            "--target", str(deps_dir_abs),
            "--quiet",
            "--disable-pip-version-check",
        ],
        cwd=None,  # use current process cwd (autobuilder root)
        timeout=timeout,
    )
    return result.returncode == 0


def test_pass_rate(branch_dir: str, timeout: int = 60) -> float:
    """Run pytest in branch_dir and return pass rate 0.0-1.0.

    Installs requirements.txt into a temporary directory first so that
    tests which import external packages (click, cryptography, etc.) don't
    all fail with ImportError.
    """
    # Use resolved absolute paths so subprocess sees correct locations
    bdir = Path(branch_dir).resolve()
    deps_dir = bdir / ".autobuilder_deps"

    env = os.environ.copy()
    if deps_dir.exists():
        shutil.rmtree(deps_dir, ignore_errors=True)

    _install_requirements(bdir, deps_dir, timeout=90)

    if deps_dir.exists():
        existing_pythonpath = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = (
            str(deps_dir) + os.pathsep + existing_pythonpath
            if existing_pythonpath
            else str(deps_dir)
        )
    # Always include the branch dir itself on PYTHONPATH so main.py is importable
    env["PYTHONPATH"] = str(bdir) + os.pathsep + env.get("PYTHONPATH", "")

    result = safe_run_subprocess(
        [sys.executable, "-m", "pytest", "--tb=short", "-q",
         "--rootdir", str(bdir),  # prevent pytest from crawling up to find pyproject.toml
         "--override-ini=asyncio_mode=auto",
         ],
        cwd=bdir,
        timeout=timeout,
        env=env,
    )

    # Cleanup
    if deps_dir.exists():
        shutil.rmtree(deps_dir, ignore_errors=True)

    if result.timed_out or result.returncode < 0:
        return 0.0

    stdout = result.stdout + result.stderr
    passed = 0
    failed = 0
    for line in stdout.splitlines():
        if "passed" in line or "failed" in line or "error" in line.lower():
            parts = line.split()
            for i, p in enumerate(parts):
                if p in ("passed,", "passed"):
                    try:
                        passed = int(parts[i - 1])
                    except (ValueError, IndexError):
                        pass
                if p in ("failed,", "failed"):
                    try:
                        failed = int(parts[i - 1])
                    except (ValueError, IndexError):
                        pass
                if p in ("error,", "error"):
                    try:
                        failed += int(parts[i - 1])
                    except (ValueError, IndexError):
                        pass

    total = passed + failed
    if total == 0:
        return 0.5  # No tests found — neutral
    return passed / total
