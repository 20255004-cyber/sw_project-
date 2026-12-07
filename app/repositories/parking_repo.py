"""Persistence queries for parking zones, spaces, and occupancy."""

from pathlib import Path
import sqlite3

from app.db import get_db_connection
from app.models.plate_normalization import (
    InvalidPlateNumber,
    normalize_plate_number,
)
from app.models.parking_space import ParkingSpace, ParkingSpaceStatus


def _normalized_space_record(row: sqlite3.Row | dict[str, object]) -> dict[str, object]:
    record = dict(row)
    plate = record.get("current_plate")
    if plate is not None:
        try:
            record["current_plate"] = normalize_plate_number(plate)
        except InvalidPlateNumber:
            # Keep pre-existing invalid values visible without changing them.
            pass
    return record


class ParkingTransaction:
    """Parking persistence operations within a caller-owned SQLite transaction."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def resolve_zone_id(self, zone_id: int | None) -> int | None:
        if zone_id is None:
            return None
        row = self._connection.execute(
            "SELECT zone_id FROM parking_zones WHERE zone_id = ?",
            (zone_id,),
        ).fetchone()
        return int(row["zone_id"]) if row is not None else None

    def get_zone_with_occupancy(
        self,
        zone_id: int,
    ) -> dict[str, object] | None:
        row = self._connection.execute(
            """
            SELECT
                zones.zone_id,
                zones.zone_name,
                zones.total_capacity,
                zones.allowed_roles,
                zones.is_active,
                COUNT(spaces.space_id) AS total_spaces,
                COALESCE(
                    SUM(CASE WHEN spaces.status = 'Occupied' THEN 1 ELSE 0 END),
                    0
                ) AS occupied_spaces,
                COALESCE(
                    SUM(CASE WHEN spaces.status = 'Available' THEN 1 ELSE 0 END),
                    0
                ) AS available_spaces
            FROM parking_zones AS zones
            LEFT JOIN parking_spaces AS spaces ON spaces.zone_id = zones.zone_id
            WHERE zones.zone_id = ?
            GROUP BY zones.zone_id
            """,
            (zone_id,),
        ).fetchone()
        return dict(row) if row is not None else None

    def find_available_space(self, zone_id: int) -> dict[str, object] | None:
        row = self._connection.execute(
            """
            SELECT
                space_id, zone_id, space_number,
                status, current_plate, updated_at
            FROM parking_spaces
            WHERE zone_id = ? AND status = 'Available'
            ORDER BY space_number, space_id
            LIMIT 1
            """,
            (zone_id,),
        ).fetchone()
        return dict(row) if row is not None else None

    def find_occupied_space(
        self,
        plate_number: str,
        zone_id: int | None = None,
    ) -> dict[str, object] | None:
        normalized_plate = normalize_plate_number(plate_number)
        if zone_id is None:
            rows = self._connection.execute(
                """
                SELECT
                    space_id, zone_id, space_number,
                    status, current_plate, updated_at
                FROM parking_spaces
                WHERE status = 'Occupied'
                ORDER BY space_id
                """
            ).fetchall()
        else:
            rows = self._connection.execute(
                """
                SELECT
                    space_id, zone_id, space_number,
                    status, current_plate, updated_at
                FROM parking_spaces
                WHERE status = 'Occupied' AND zone_id = ?
                ORDER BY space_id
                """,
                (zone_id,),
            ).fetchall()
        for row in rows:
            record = _normalized_space_record(row)
            if record["current_plate"] == normalized_plate:
                return record
        return None

    def save_space_transition(
        self,
        space: ParkingSpace,
        expected_status: ParkingSpaceStatus,
    ) -> bool:
        if space.space_id is None:
            return False
        record = space.to_record()
        cursor = self._connection.execute(
            """
            UPDATE parking_spaces
            SET status = ?, current_plate = ?, updated_at = ?
            WHERE space_id = ? AND status = ?
            """,
            (
                record["status"],
                record["current_plate"],
                record["updated_at"],
                space.space_id,
                expected_status.value,
            ),
        )
        return cursor.rowcount == 1


def get_all_zones(db_path: str | Path | None = None) -> list[dict[str, object]]:
    with get_db_connection(db_path) as connection:
        rows = connection.execute(
            """
            SELECT zone_id, zone_name, total_capacity, allowed_roles, is_active
            FROM parking_zones
            ORDER BY zone_id
            """
        ).fetchall()
    return [dict(row) for row in rows]


def get_zone_by_id(
    zone_id: int,
    db_path: str | Path | None = None,
) -> dict[str, object] | None:
    with get_db_connection(db_path) as connection:
        row = connection.execute(
            """
            SELECT zone_id, zone_name, total_capacity, allowed_roles, is_active
            FROM parking_zones
            WHERE zone_id = ?
            """,
            (zone_id,),
        ).fetchone()
    return dict(row) if row is not None else None


def get_spaces_by_zone(
    zone_id: int,
    db_path: str | Path | None = None,
) -> list[dict[str, object]]:
    with get_db_connection(db_path) as connection:
        rows = connection.execute(
            """
            SELECT space_id, zone_id, space_number, status, current_plate, updated_at
            FROM parking_spaces
            WHERE zone_id = ?
            ORDER BY space_number, space_id
            """,
            (zone_id,),
        ).fetchall()
    return [_normalized_space_record(row) for row in rows]


def get_space_by_id(
    space_id: int,
    db_path: str | Path | None = None,
) -> dict[str, object] | None:
    with get_db_connection(db_path) as connection:
        row = connection.execute(
            """
            SELECT space_id, zone_id, space_number, status, current_plate, updated_at
            FROM parking_spaces
            WHERE space_id = ?
            """,
            (space_id,),
        ).fetchone()
    return _normalized_space_record(row) if row is not None else None


def get_available_space_count(
    zone_id: int,
    db_path: str | Path | None = None,
) -> int:
    with get_db_connection(db_path) as connection:
        row = connection.execute(
            """
            SELECT COUNT(*) AS space_count
            FROM parking_spaces
            WHERE zone_id = ? AND status = 'Available'
            """,
            (zone_id,),
        ).fetchone()
    return int(row["space_count"])


def get_occupied_space_count(
    zone_id: int,
    db_path: str | Path | None = None,
) -> int:
    with get_db_connection(db_path) as connection:
        row = connection.execute(
            """
            SELECT COUNT(*) AS space_count
            FROM parking_spaces
            WHERE zone_id = ? AND status = 'Occupied'
            """,
            (zone_id,),
        ).fetchone()
    return int(row["space_count"])


def get_occupancy_summary(
    db_path: str | Path | None = None,
    *,
    zone_id: int | None = None,
) -> list[dict[str, object]]:
    with get_db_connection(db_path) as connection:
        rows = connection.execute(
            """
            SELECT
                zones.zone_id,
                zones.zone_name,
                zones.total_capacity,
                zones.allowed_roles,
                zones.is_active,
                COUNT(spaces.space_id) AS total_spaces,
                COALESCE(
                    SUM(CASE WHEN spaces.status = 'Available' THEN 1 ELSE 0 END),
                    0
                ) AS available_spaces,
                COALESCE(
                    SUM(CASE WHEN spaces.status = 'Occupied' THEN 1 ELSE 0 END),
                    0
                ) AS occupied_spaces,
                COALESCE(
                    SUM(
                        CASE
                            WHEN spaces.space_id IS NOT NULL AND (
                                spaces.status IS NULL
                                OR spaces.status NOT IN ('Available', 'Occupied')
                                OR (
                                    spaces.status = 'Available'
                                    AND spaces.current_plate IS NOT NULL
                                )
                                OR (
                                    spaces.status = 'Occupied'
                                    AND (
                                        spaces.current_plate IS NULL
                                        OR length(trim(spaces.current_plate)) = 0
                                    )
                                )
                            )
                            THEN 1 ELSE 0
                        END
                    ),
                    0
                ) AS invalid_spaces,
                MAX(spaces.updated_at) AS last_updated
            FROM parking_zones AS zones
            LEFT JOIN parking_spaces AS spaces ON spaces.zone_id = zones.zone_id
            WHERE (? IS NULL OR zones.zone_id = ?)
            GROUP BY zones.zone_id
            ORDER BY zones.zone_id
            """,
            (zone_id, zone_id),
        ).fetchall()
    return [dict(row) for row in rows]


def get_duplicate_occupied_plates(
    db_path: str | Path | None = None,
) -> list[dict[str, object]]:
    """Return plates persisted in more than one occupied space."""
    with get_db_connection(db_path) as connection:
        rows = connection.execute(
            """
            SELECT current_plate, zone_id
            FROM parking_spaces
            WHERE status = 'Occupied' AND current_plate IS NOT NULL
            ORDER BY space_id
            """
        ).fetchall()
    grouped: dict[str, list[int]] = {}
    for row in rows:
        record = _normalized_space_record(row)
        plate = record["current_plate"]
        zone = record["zone_id"]
        grouped.setdefault(str(plate), []).append(int(zone))
    return [
        {
            "plate_number": plate,
            "occupied_count": len(zones),
            "zone_ids": ",".join(str(zone) for zone in sorted(set(zones))),
        }
        for plate, zones in sorted(grouped.items())
        if len(zones) > 1
    ]
