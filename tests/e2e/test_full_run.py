"""End-to-end test skeleton. Requires ANTHROPIC_API_KEY to run real LLM."""

import os
import pytest


@pytest.mark.skipif(
    not os.getenv("ANTHROPIC_API_KEY"),
    reason="Requires ANTHROPIC_API_KEY"
)
def test_full_run_smoke():
    """Smoke test: submit a run, verify it completes without crashing."""
    from typer.testing import CliRunner
    from autobuilder.cli.app import app

    runner = CliRunner()
    result = runner.invoke(app, [
        "run", "submit",
        "--objective", "build a hello world Flask app",
    ])
    assert result.exit_code == 0, f"Failed: {result.output}"
    assert "completed" in result.output.lower() or "run created" in result.output.lower()
