"""SQLite connection management and shared application schema."""

from contextlib import contextmanager
import sqlite3
from pathlib import Path
from typing import Generator

from config import Config


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    university_id TEXT UNIQUE,
    full_name TEXT NOT NULL CHECK (length(trim(full_name)) > 0),
    email TEXT NOT NULL CHECK (length(trim(email)) > 0),
    role TEXT NOT NULL CHECK (length(trim(role)) > 0),
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS vehicles (
    vehicle_id INTEGER PRIMARY KEY,
    owner_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    plate_number TEXT NOT NULL COLLATE NOCASE UNIQUE
        CHECK (length(trim(plate_number)) > 0),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS parking_zones (
    zone_id INTEGER PRIMARY KEY,
    zone_name TEXT NOT NULL UNIQUE CHECK (length(trim(zone_name)) > 0),
    total_capacity INTEGER NOT NULL CHECK (total_capacity >= 0),
    allowed_roles TEXT NOT NULL DEFAULT '[]',
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1))
);

CREATE TABLE IF NOT EXISTS parking_spaces (
    space_id INTEGER PRIMARY KEY,
    zone_id INTEGER NOT NULL REFERENCES parking_zones(zone_id)
        ON DELETE RESTRICT,
    space_number TEXT NOT NULL CHECK (length(trim(space_number)) > 0),
    status TEXT NOT NULL CHECK (status IN ('Available', 'Occupied')),
    current_plate TEXT,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (zone_id, space_number),
    CHECK (
        (status = 'Available' AND current_plate IS NULL)
        OR (
            status = 'Occupied'
            AND current_plate IS NOT NULL
            AND length(trim(current_plate)) > 0
        )
    )
);

CREATE TABLE IF NOT EXISTS permits (
    permit_id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    vehicle_id INTEGER NOT NULL REFERENCES vehicles(vehicle_id)
        ON DELETE RESTRICT,
    zone_id INTEGER NOT NULL REFERENCES parking_zones(zone_id)
        ON DELETE RESTRICT,
    status TEXT NOT NULL,
    valid_from TEXT NOT NULL,
    valid_until TEXT NOT NULL,
    qr_token_hash TEXT UNIQUE,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (valid_until >= valid_from)
);

CREATE TABLE IF NOT EXISTS visitor_passes (
    visitor_pass_id INTEGER PRIMARY KEY,
    host_user_id INTEGER NOT NULL REFERENCES users(user_id)
        ON DELETE RESTRICT,
    visitor_name TEXT NOT NULL CHECK (length(trim(visitor_name)) > 0),
    vehicle_plate TEXT NOT NULL CHECK (length(trim(vehicle_plate)) > 0),
    zone_id INTEGER NOT NULL REFERENCES parking_zones(zone_id)
        ON DELETE RESTRICT,
    status TEXT NOT NULL,
    valid_from TEXT NOT NULL,
    valid_until TEXT NOT NULL,
    qr_token_hash TEXT UNIQUE,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (valid_until >= valid_from)
);

CREATE TABLE IF NOT EXISTS gate_entries (
    entry_id INTEGER PRIMARY KEY,
    plate_number TEXT CHECK (
        plate_number IS NULL OR length(trim(plate_number)) > 0
    ),
    zone_id INTEGER REFERENCES parking_zones(zone_id) ON DELETE SET NULL,
    event_type TEXT NOT NULL CHECK (event_type IN ('ENTRY', 'EXIT')),
    authorization_type TEXT NOT NULL,
    decision TEXT NOT NULL CHECK (decision IN ('GRANTED', 'DENIED')),
    reason TEXT NOT NULL,
    execution_time_ms REAL NOT NULL CHECK (execution_time_ms >= 0),
    event_timestamp TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS violations (
    violation_id INTEGER PRIMARY KEY,
    vehicle_id INTEGER NOT NULL REFERENCES vehicles(vehicle_id)
        ON DELETE RESTRICT,
    officer_id INTEGER NOT NULL REFERENCES users(user_id)
        ON DELETE RESTRICT,
    description TEXT NOT NULL,
    status TEXT NOT NULL,
    amount REAL NOT NULL CHECK (amount >= 0),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS payments (
    payment_id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    related_type TEXT NOT NULL,
    related_id INTEGER NOT NULL,
    amount REAL NOT NULL CHECK (amount >= 0),
    status TEXT NOT NULL,
    transaction_reference TEXT UNIQUE,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS appeals (
    appeal_id INTEGER PRIMARY KEY,
    violation_id INTEGER NOT NULL REFERENCES violations(violation_id)
        ON DELETE RESTRICT,
    user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    reason TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_vehicles_owner_id
    ON vehicles(owner_id);
CREATE INDEX IF NOT EXISTS idx_parking_spaces_zone_status
    ON parking_spaces(zone_id, status);
CREATE UNIQUE INDEX IF NOT EXISTS idx_parking_spaces_occupied_plate
    ON parking_spaces(current_plate COLLATE NOCASE)
    WHERE status = 'Occupied';
CREATE INDEX IF NOT EXISTS idx_permits_user_status
    ON permits(user_id, status);
CREATE INDEX IF NOT EXISTS idx_permits_vehicle_status
    ON permits(vehicle_id, status);
CREATE INDEX IF NOT EXISTS idx_visitor_passes_host_status
    ON visitor_passes(host_user_id, status);
CREATE INDEX IF NOT EXISTS idx_visitor_passes_zone_status
    ON visitor_passes(zone_id, status);
CREATE INDEX IF NOT EXISTS idx_gate_entries_timestamp
    ON gate_entries(event_timestamp DESC, entry_id DESC);
CREATE INDEX IF NOT EXISTS idx_gate_entries_plate_timestamp
    ON gate_entries(plate_number, event_timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_gate_entries_zone_timestamp
    ON gate_entries(zone_id, event_timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_violations_vehicle_status
    ON violations(vehicle_id, status);
CREATE INDEX IF NOT EXISTS idx_violations_officer_id
    ON violations(officer_id);
CREATE INDEX IF NOT EXISTS idx_payments_user_created
    ON payments(user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_appeals_violation_id
    ON appeals(violation_id);
CREATE INDEX IF NOT EXISTS idx_appeals_user_status
    ON appeals(user_id, status);
"""


def _database_path(db_path: str | Path | None = None) -> Path:
    return Path(db_path if db_path is not None else Config.DATABASE_PATH)


@contextmanager
def get_db_connection(
    db_path: str | Path | None = None,
) -> Generator[sqlite3.Connection, None, None]:
    """Yield a foreign-key-enabled connection and commit or roll back its work."""
    database_path = _database_path(db_path)
    database_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(database_path)
    connection.row_factory = sqlite3.Row
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        if connection.execute("PRAGMA foreign_keys").fetchone()[0] != 1:
            raise sqlite3.DatabaseError("SQLite foreign key enforcement is unavailable.")
        yield connection
        connection.commit()
    except BaseException:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize_database(db_path: str | Path | None = None) -> None:
    """Create the shared schema and apply safe, data-preserving migrations."""
    with get_db_connection(db_path) as connection:
        connection.executescript(f"BEGIN IMMEDIATE;\n{SCHEMA_SQL}\nCOMMIT;")
        _migrate_nullable_gate_entry_plate(connection)


def _migrate_nullable_gate_entry_plate(connection: sqlite3.Connection) -> None:
    """Allow denied events without a valid plate, copying all rows unchanged."""
    columns = connection.execute("PRAGMA table_info(gate_entries)").fetchall()
    plate_column = next(
        (column for column in columns if column["name"] == "plate_number"),
        None,
    )
    if plate_column is None or plate_column["notnull"] == 0:
        return

    connection.execute("BEGIN IMMEDIATE")
    try:
        connection.execute(
            """
            CREATE TABLE gate_entries_new (
                entry_id INTEGER PRIMARY KEY,
                plate_number TEXT CHECK (
                    plate_number IS NULL OR length(trim(plate_number)) > 0
                ),
                zone_id INTEGER REFERENCES parking_zones(zone_id)
                    ON DELETE SET NULL,
                event_type TEXT NOT NULL CHECK (event_type IN ('ENTRY', 'EXIT')),
                authorization_type TEXT NOT NULL,
                decision TEXT NOT NULL CHECK (decision IN ('GRANTED', 'DENIED')),
                reason TEXT NOT NULL,
                execution_time_ms REAL NOT NULL CHECK (execution_time_ms >= 0),
                event_timestamp TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        connection.execute(
            """
            INSERT INTO gate_entries_new (
                entry_id, plate_number, zone_id, event_type,
                authorization_type, decision, reason, execution_time_ms,
                event_timestamp
            )
            SELECT entry_id, plate_number, zone_id, event_type,
                   authorization_type, decision, reason, execution_time_ms,
                   event_timestamp
            FROM gate_entries
            """
        )
        connection.execute("DROP TABLE gate_entries")
        connection.execute("ALTER TABLE gate_entries_new RENAME TO gate_entries")
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_gate_entries_timestamp "
            "ON gate_entries(event_timestamp DESC, entry_id DESC)"
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_gate_entries_plate_timestamp "
            "ON gate_entries(plate_number, event_timestamp DESC)"
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_gate_entries_zone_timestamp "
            "ON gate_entries(zone_id, event_timestamp DESC)"
        )
    except BaseException:
        connection.rollback()
        raise


if __name__ == "__main__":
    initialize_database()
    print(f"Initialized database at {_database_path()}")
