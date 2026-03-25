"""Base repository ABC."""

from abc import ABC
import aiosqlite


class BaseRepository(ABC):
    def __init__(self, db: aiosqlite.Connection) -> None:
        self.db = db
