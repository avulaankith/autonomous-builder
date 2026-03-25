"""File scaffold tool — write files to disk."""

from __future__ import annotations

from pathlib import Path

import structlog
from langchain_core.tools import tool

log = structlog.get_logger()


@tool
def scaffold_file(path: str, content: str) -> str:
    """Write content to a file path. Creates parent directories as needed."""
    try:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        log.debug("scaffold.wrote", path=path, size=len(content))
        return f"OK: wrote {len(content)} chars to {path}"
    except Exception as e:
        return f"ERROR: {e}"
