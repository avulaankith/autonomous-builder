"""Settings loader."""

from functools import lru_cache

from .settings import Settings


@lru_cache(maxsize=1)
def load_settings() -> Settings:
    """Load settings from env + TOML config. Cached after first call."""
    return Settings()


def reload_settings() -> Settings:
    """Force reload settings (clears cache)."""
    load_settings.cache_clear()
    return load_settings()
