"""Persistence queries for gate-attempt history."""

from contextlib import contextmanager
from pathlib import Path
import sqlite3
from typing import Generator

from app.db import get_db_connection
from app.models.gate_entry import GateEntry
from app.models.plate_normalization import normalize_plate_number
from app.repositories.parking_repo import ParkingTransaction


def _normalized_gate_record(row: sqlite3.Row | dict[str, object]) -> dict[str, object]:
    record = dict(row)
    plate = record.get("plate_number")
    if isinstance(plate, str):
        try:
            record["plate_number"] = normalize_plate_number(plate)
        except ValueError:
            # Historical rows are returned as stored; reading history must not
            # rewrite or hide values that predate the strict plate rule.
            pass
    return record


def _insert_gate_entry(
    connection: sqlite3.Connection,
    plate_number: str | None,
    zone_id: int | None,
    event_type: str,
    authorization_type: str,
    decision: str,
    reason: str,
    execution_time_ms: float,
    event_timestamp: str | None,
) -> int:
    if plate_number is None:
        if decision != "DENIED":
            raise ValueError("A granted Gate event requires a plate_number.")
    else:
        plate_number = normalize_plate_number(plate_number)
    if event_timestamp is None:
        cursor = connection.execute(
            """
            INSERT INTO gate_entries (
                plate_number,
                zone_id,
                event_type,
                authorization_type,
                decision,
                reason,
                execution_time_ms
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                plate_number,
                zone_id,
                event_type,
                authorization_type,
                decision,
                reason,
                execution_time_ms,
            ),
        )
    else:
        cursor = connection.execute(
            """
            INSERT INTO gate_entries (
                plate_number,
                zone_id,
                event_type,
                authorization_type,
                decision,
                reason,
                execution_time_ms,
                event_timestamp
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                plate_number,
                zone_id,
                event_type,
                authorization_type,
                decision,
                reason,
                execution_time_ms,
                event_timestamp,
            ),
        )
    return int(cursor.lastrowid)


class GateOperationTransaction:
    """Atomic parking and gate-history writes for one gate decision."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self.parking = ParkingTransaction(connection)
        self._connection = connection

    def save_gate_entry(self, entry: GateEntry) -> int:
        record = entry.to_record()
        return _insert_gate_entry(
            self._connection,
            plate_number=entry.plate_number,
            zone_id=entry.zone_id,
            event_type=entry.event_type.value,
            authorization_type=entry.authorization_type,
            decision=entry.decision.value,
            reason=entry.reason,
            execution_time_ms=entry.execution_time_ms,
            event_timestamp=str(record["event_timestamp"]),
        )

    def update_execution_time(self, entry_id: int, latency_ms: float) -> None:
        cursor = self._connection.execute(
            "UPDATE gate_entries SET execution_time_ms = ? WHERE entry_id = ?",
            (latency_ms, entry_id),
        )
        if cursor.rowcount != 1:
            raise sqlite3.DatabaseError("The gate event latency could not be updated.")


@contextmanager
def gate_operation(
    db_path: str | Path | None = None,
) -> Generator[GateOperationTransaction, None, None]:
    """Run occupancy and gate-history writes under one immediate transaction."""
    with get_db_connection(db_path) as connection:
        connection.execute("BEGIN IMMEDIATE")
        yield GateOperationTransaction(connection)


def save_gate_entry(
    plate_number: str | None,
    zone_id: int | None,
    event_type: str,
    authorization_type: str,
    decision: str,
    reason: str,
    execution_time_ms: float,
    event_timestamp: str | None = None,
    db_path: str | Path | None = None,
) -> int:
    """Persist a gate attempt and return its generated entry ID."""
    with get_db_connection(db_path) as connection:
        return _insert_gate_entry(
            connection,
            plate_number,
            zone_id,
            event_type,
            authorization_type,
            decision,
            reason,
            execution_time_ms,
            event_timestamp,
        )


def get_recent_gate_entries(
    limit: int = 50,
    db_path: str | Path | None = None,
) -> list[dict[str, object]]:
    if limit < 1:
        raise ValueError("limit must be a positive integer.")
    with get_db_connection(db_path) as connection:
        rows = connection.execute(
            """
            SELECT
                entry_id,
                plate_number,
                zone_id,
                event_type,
                authorization_type,
                decision,
                reason,
                execution_time_ms,
                event_timestamp
            FROM gate_entries
            ORDER BY event_timestamp DESC, entry_id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [_normalized_gate_record(row) for row in rows]


def get_gate_entry_by_id(
    entry_id: int,
    db_path: str | Path | None = None,
) -> dict[str, object] | None:
    with get_db_connection(db_path) as connection:
        row = connection.execute(
            """
            SELECT
                entry_id,
                plate_number,
                zone_id,
                event_type,
                authorization_type,
                decision,
                reason,
                execution_time_ms,
                event_timestamp
            FROM gate_entries
            WHERE entry_id = ?
            """,
            (entry_id,),
        ).fetchone()
    return _normalized_gate_record(row) if row is not None else None
