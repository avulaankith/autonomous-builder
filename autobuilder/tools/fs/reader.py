"""File reader tool."""

from __future__ import annotations

from pathlib import Path

from langchain_core.tools import tool


@tool
def read_file(path: str, max_chars: int = 8000) -> str:
    """Read a file. Returns content up to max_chars."""
    try:
        content = Path(path).read_text(encoding="utf-8")
        if len(content) > max_chars:
            return content[:max_chars] + f"\n... (truncated, {len(content)} total chars)"
        return content
    except FileNotFoundError:
        return f"ERROR: file not found: {path}"
    except Exception as e:
        return f"ERROR: {e}"
