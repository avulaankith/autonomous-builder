"""ULID generation utilities."""

from ulid import ULID


def new_ulid() -> str:
    """Generate a new ULID string."""
    return str(ULID())
