"""Repeatable development/test seed data for the shared database schema."""

from pathlib import Path

from app.db import get_db_connection, initialize_database


def seed_database(db_path: str | Path | None = None) -> None:
    """Insert clearly fictional records without replacing existing data."""
    initialize_database(db_path)
    with get_db_connection(db_path) as connection:
        connection.executemany(
            """
            INSERT INTO users (university_id, full_name, email, role)
            SELECT :university_id, :full_name, :email, :role
            WHERE NOT EXISTS (
                SELECT 1
                FROM users
                WHERE university_id IS :university_id OR email = :email
            )
            """,
            [
                {
                    "university_id": "TEST-STUDENT-001",
                    "full_name": "Test Student One",
                    "email": "student.one@example.test",
                    "role": "student",
                },
                {
                    "university_id": "TEST-STAFF-001",
                    "full_name": "Test Staff One",
                    "email": "staff.one@example.test",
                    "role": "staff",
                },
                {
                    "university_id": None,
                    "full_name": "Test Visitor One",
                    "email": "visitor.one@example.test",
                    "role": "visitor",
                },
                {
                    "university_id": "TEST-OFFICER-001",
                    "full_name": "Test Officer One",
                    "email": "officer.one@example.test",
                    "role": "officer",
                },
                {
                    "university_id": "TEST-ADMIN-001",
                    "full_name": "Test Administrator One",
                    "email": "administrator.one@example.test",
                    "role": "administrator",
                },
            ],
        )
        connection.executemany(
            """
            INSERT INTO parking_zones (zone_name, total_capacity, allowed_roles)
            VALUES (:zone_name, :total_capacity, '[]')
            ON CONFLICT(zone_name) DO NOTHING
            """,
            [
                {"zone_name": "TEST-ZONE-ALPHA", "total_capacity": 3},
                {"zone_name": "TEST-ZONE-BRAVO", "total_capacity": 2},
                {"zone_name": "TEST-ZONE-CHARLIE", "total_capacity": 4},
            ],
        )
        connection.executemany(
            """
            INSERT INTO parking_spaces (zone_id, space_number, status)
            SELECT zone_id, :space_number, 'Available'
            FROM parking_zones
            WHERE zone_name = :zone_name
            ON CONFLICT(zone_id, space_number) DO NOTHING
            """,
            [
                {"zone_name": "TEST-ZONE-ALPHA", "space_number": "A-01"},
                {"zone_name": "TEST-ZONE-ALPHA", "space_number": "A-02"},
                {"zone_name": "TEST-ZONE-ALPHA", "space_number": "A-03"},
                {"zone_name": "TEST-ZONE-BRAVO", "space_number": "B-01"},
                {"zone_name": "TEST-ZONE-BRAVO", "space_number": "B-02"},
                {"zone_name": "TEST-ZONE-CHARLIE", "space_number": "C-01"},
                {"zone_name": "TEST-ZONE-CHARLIE", "space_number": "C-02"},
                {"zone_name": "TEST-ZONE-CHARLIE", "space_number": "C-03"},
                {"zone_name": "TEST-ZONE-CHARLIE", "space_number": "C-04"},
            ],
        )
        connection.executemany(
            """
            INSERT INTO vehicles (owner_id, plate_number)
            SELECT user_id, :plate_number
            FROM users
            WHERE university_id = :university_id
            ON CONFLICT(plate_number) DO NOTHING
            """,
            [
                {
                    "university_id": "TEST-STUDENT-001",
                    "plate_number": "TST001",
                },
                {
                    "university_id": "TEST-STAFF-001",
                    "plate_number": "TST002",
                },
            ],
        )


if __name__ == "__main__":
    seed_database()
    print("Inserted fictional development/test seed data.")
