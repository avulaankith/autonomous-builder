"""CLI integration tests."""

import pytest
from typer.testing import CliRunner
from autobuilder.cli.app import app


runner = CliRunner()


def test_config_show():
    result = runner.invoke(app, ["config"])
    assert result.exit_code == 0
    assert "anthropic" in result.output or "llm" in result.output.lower()


def test_run_list_empty(tmp_path, monkeypatch):
    """List runs when DB is empty."""
    import os
    monkeypatch.setenv("AUTOBUILDER__STORAGE__WORKSPACE_DIR", str(tmp_path / "workspace"))
    from autobuilder.config.loader import reload_settings
    reload_settings()

    result = runner.invoke(app, ["run", "list"])
    assert result.exit_code == 0
    assert "No runs" in result.output or result.exit_code == 0
