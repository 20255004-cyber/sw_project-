"""Read-only application service for persisted Gate history."""

from pathlib import Path
import sqlite3

from app.repositories import gate_repo


class GateHistoryPersistenceError(RuntimeError):
    """Raised when persisted Gate history cannot be retrieved."""


class GateHistoryService:
    """Expose newest-first Gate events independently of access integrations."""

    def __init__(self, db_path: str | Path | None = None) -> None:
        self._db_path = db_path

    def get_recent_gate_entries(
        self,
        limit: int = 50,
    ) -> list[dict[str, object]]:
        if type(limit) is not int or limit < 1:
            raise ValueError("limit must be a positive integer.")
        try:
            return gate_repo.get_recent_gate_entries(
                limit=limit,
                db_path=self._db_path,
            )
        except sqlite3.Error as error:
            raise GateHistoryPersistenceError(
                "Gate history could not be retrieved."
            ) from error


__all__ = ["GateHistoryPersistenceError", "GateHistoryService"]
