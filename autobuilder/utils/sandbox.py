"""Safe subprocess execution utilities."""

import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass
class SubprocessResult:
    returncode: int
    stdout: str
    stderr: str
    timed_out: bool = False


def safe_run_subprocess(
    cmd: list[str],
    cwd: Path | str | None = None,
    timeout: int = 60,
    env: dict | None = None,
) -> SubprocessResult:
    """Run a subprocess with timeout and capture output.

    Does NOT use shell=True to prevent injection.
    """
    try:
        result = subprocess.run(
            cmd,
            cwd=cwd,
            timeout=timeout,
            capture_output=True,
            text=True,
            env=env,
        )
        return SubprocessResult(
            returncode=result.returncode,
            stdout=result.stdout,
            stderr=result.stderr,
        )
    except subprocess.TimeoutExpired as e:
        return SubprocessResult(
            returncode=-1,
            stdout=e.stdout.decode() if e.stdout else "",
            stderr=e.stderr.decode() if e.stderr else "",
            timed_out=True,
        )
    except Exception as e:
        return SubprocessResult(
            returncode=-1,
            stdout="",
            stderr=str(e),
        )
