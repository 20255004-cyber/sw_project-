"""Authoritative parking occupancy summaries and supplementary sensor checks."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import sqlite3

from app.models import (
    OccupancySensorFeed,
    OccupancySensorUnavailableError,
    ParkingZone,
)
from app.models._timestamps import parse_timestamp
from app.repositories import gate_repo, parking_repo


OccupancyIssue = dict[str, object]


class OccupancyPersistenceError(RuntimeError):
    """Raised when persisted occupancy cannot be read safely."""


class OccupancyDataInconsistencyError(RuntimeError):
    """Raised when stored values cannot be represented as valid occupancy."""

    def __init__(self, issues: list[OccupancyIssue]) -> None:
        self.issues = issues
        super().__init__("Persisted occupancy data is inconsistent.")


class ZoneNotFoundError(LookupError):
    """Raised when a requested parking zone does not exist."""


@dataclass(slots=True)
class _OccupancySnapshot:
    zones: list[dict[str, object]]
    issues: list[OccupancyIssue]
    has_errors: bool
    sensor_status: str
    sensor_message: str
    sensor_readings: dict[int, int]


class OccupancyService:
    """Read persisted occupancy, report anomalies, and compare sensor readings."""

    def __init__(
        self,
        db_path: str | Path | None = None,
        sensor_feed: OccupancySensorFeed | None = None,
    ) -> None:
        self._db_path = db_path
        self._sensor_feed = sensor_feed

    def get_zone_occupancy(self, zone_id: int) -> dict[str, object]:
        """Return one zone's persisted occupancy and supplementary sensor state."""
        snapshot = self._load_snapshot(zone_id=zone_id)
        if not snapshot.zones:
            if snapshot.has_errors:
                raise OccupancyDataInconsistencyError(snapshot.issues)
            raise ZoneNotFoundError("The requested parking zone was not found.")
        self._raise_for_inconsistent_data(snapshot)
        return snapshot.zones[0]

    def get_all_zones_occupancy(self) -> list[dict[str, object]]:
        """Return every zone's occupancy using persisted space records."""
        snapshot = self._load_snapshot()
        self._raise_for_inconsistent_data(snapshot)
        return snapshot.zones

    def get_occupancy_summary(self) -> dict[str, int | float]:
        """Aggregate capacity and occupancy across all parking zones."""
        snapshot = self._load_snapshot(include_sensor=False)
        self._raise_for_inconsistent_data(snapshot)
        return self._overall_summary(snapshot.zones)

    def get_sensor_comparison(self, zone_id: int) -> dict[str, object]:
        """Compare a zone's sensor observation with its persisted occupancy."""
        zone = self.get_zone_occupancy(zone_id)
        return {
            "zone_id": zone["zone_id"],
            "zone_name": zone["zone_name"],
            "persisted_occupied_spaces": zone["occupied_spaces"],
            "sensor_status": zone["sensor_status"],
            "sensor_occupied_spaces": zone["sensor_occupied_spaces"],
            "matches": zone["sensor_matches"],
            "message": zone["sensor_message"],
        }

    def validate_occupancy_consistency(self) -> dict[str, object]:
        """Return validation findings without repairing database or sensor data."""
        snapshot = self._load_snapshot()
        return {
            "is_consistent": not snapshot.has_errors,
            "has_warnings": any(
                issue["severity"] == "WARNING" for issue in snapshot.issues
            ),
            "issues": snapshot.issues,
        }

    def get_dashboard_data(self) -> dict[str, object]:
        """Build the dashboard payload with one occupancy query and recent events."""
        snapshot = self._load_snapshot()
        self._raise_for_inconsistent_data(snapshot)
        try:
            recent_activity = gate_repo.get_recent_gate_entries(
                limit=5,
                db_path=self._db_path,
            )
        except sqlite3.Error as error:
            raise OccupancyPersistenceError(
                "Recent gate activity could not be retrieved."
            ) from error

        zone_timestamps = [
            parse_timestamp(zone["last_updated"], "last_updated")
            for zone in snapshot.zones
            if isinstance(zone["last_updated"], str)
        ]
        return {
            "zones": snapshot.zones,
            "overall": self._overall_summary(snapshot.zones),
            "sensor_status": snapshot.sensor_status,
            "sensor_message": snapshot.sensor_message,
            "consistency": {
                "is_consistent": not snapshot.has_errors,
                "issues": snapshot.issues,
            },
            "last_updated": (
                self._format_utc(max(zone_timestamps)) if zone_timestamps else None
            ),
            "generated_at": self._format_utc(datetime.now(timezone.utc)),
            "recent_gate_activity": recent_activity,
        }

    def _load_snapshot(
        self,
        zone_id: int | None = None,
        include_sensor: bool = True,
    ) -> _OccupancySnapshot:
        try:
            rows = parking_repo.get_occupancy_summary(
                self._db_path,
                zone_id=zone_id,
            )
            duplicate_plates = parking_repo.get_duplicate_occupied_plates(
                self._db_path
            )
        except sqlite3.Error as error:
            raise OccupancyPersistenceError(
                "Parking occupancy could not be retrieved."
            ) from error

        sensor_status, sensor_message, sensor_readings, sensor_issues = (
            self._read_sensor() if include_sensor else ("NOT_CHECKED", "", {}, [])
        )
        issues: list[OccupancyIssue] = list(sensor_issues)
        zone_summaries: list[dict[str, object]] = []
        has_errors = any(issue["severity"] == "ERROR" for issue in issues)
        known_zone_ids: set[int] = set()

        for row in rows:
            raw_zone_id = row.get("zone_id")
            if type(raw_zone_id) is int:
                known_zone_ids.add(raw_zone_id)
            zone, local_issues, fatal = self._build_zone_summary(
                row,
                sensor_status,
                sensor_message,
                sensor_readings,
            )
            issues.extend(local_issues)
            has_errors = has_errors or fatal
            if zone is not None:
                zone_summaries.append(zone)

        for duplicate in duplicate_plates:
            duplicate_zone_ids = self._parse_zone_ids(duplicate.get("zone_ids"))
            if zone_id is not None and zone_id not in duplicate_zone_ids:
                continue
            count = duplicate.get("occupied_count")
            count_text = str(count) if type(count) is int else "multiple"
            issues.append(
                self._issue(
                    "DUPLICATE_VEHICLE_OCCUPANCY",
                    f"A vehicle is recorded in {count_text} occupied spaces.",
                    "ERROR",
                    zone_id if zone_id is not None else None,
                )
            )
            has_errors = True

        if include_sensor:
            for unknown_zone_id in sorted(set(sensor_readings) - known_zone_ids):
                issues.append(
                    self._issue(
                        "SENSOR_UNKNOWN_ZONE",
                        "The sensor reported a zone not present in the database.",
                        "WARNING",
                        unknown_zone_id,
                    )
                )

        return _OccupancySnapshot(
            zones=zone_summaries,
            issues=issues,
            has_errors=has_errors,
            sensor_status=sensor_status,
            sensor_message=sensor_message,
            sensor_readings=sensor_readings,
        )

    def _build_zone_summary(
        self,
        row: dict[str, object],
        sensor_status: str,
        sensor_message: str,
        sensor_readings: dict[int, int],
    ) -> tuple[dict[str, object] | None, list[OccupancyIssue], bool]:
        zone_id = row.get("zone_id")
        issues: list[OccupancyIssue] = []
        if type(zone_id) is not int:
            return (
                None,
                [
                    self._issue(
                        "INVALID_ZONE_DATA",
                        "A zone record contains an invalid identifier.",
                        "ERROR",
                        None,
                    )
                ],
                True,
            )

        integer_fields = (
            "total_capacity",
            "occupied_spaces",
            "available_spaces",
            "total_spaces",
            "invalid_spaces",
        )
        if any(type(row.get(field)) is not int for field in integer_fields):
            return (
                None,
                [
                    self._issue(
                        "INVALID_OCCUPANCY_COUNTS",
                        "A zone contains invalid occupancy counts.",
                        "ERROR",
                        zone_id,
                    )
                ],
                True,
            )

        capacity = row["total_capacity"]
        occupied = row["occupied_spaces"]
        persisted_available = row["available_spaces"]
        physical_spaces = row["total_spaces"]
        invalid_spaces = row["invalid_spaces"]
        if occupied > capacity:
            return (
                None,
                [
                    self._issue(
                        "OCCUPANCY_EXCEEDS_CAPACITY",
                        f"Zone {zone_id} has more occupied spaces than configured capacity.",
                        "ERROR",
                        zone_id,
                    )
                ],
                True,
            )
        try:
            domain_zone = ParkingZone.from_record(row, occupied_spaces=occupied)
        except ValueError:
            return (
                None,
                [
                    self._issue(
                        "INVALID_ZONE_DATA",
                        "Zone configuration or occupancy violates its data contract.",
                        "ERROR",
                        zone_id,
                    )
                ],
                True,
            )

        fatal = False
        if invalid_spaces:
            issues.append(
                self._issue(
                    "INVALID_SPACE_STATE",
                    f"Zone {zone_id} contains {invalid_spaces} invalid parking-space record(s).",
                    "ERROR",
                    zone_id,
                )
            )
            fatal = True
        if occupied + persisted_available != physical_spaces:
            issues.append(
                self._issue(
                    "OCCUPANCY_COUNT_MISMATCH",
                    f"Zone {zone_id} space states do not match the stored space count.",
                    "ERROR",
                    zone_id,
                )
            )
            fatal = True
        if capacity != physical_spaces:
            issues.append(
                self._issue(
                    "CAPACITY_SPACE_COUNT_MISMATCH",
                    f"Zone {zone_id} configured capacity differs from its physical space records.",
                    "WARNING",
                    zone_id,
                )
            )

        raw_last_updated = row.get("last_updated")
        try:
            last_updated = (
                self._format_utc(parse_timestamp(raw_last_updated, "last_updated"))
                if isinstance(raw_last_updated, (str, datetime))
                else None
            )
        except ValueError:
            last_updated = None
            issues.append(
                self._issue(
                    "INVALID_LAST_UPDATED",
                    f"Zone {zone_id} has an invalid space update timestamp.",
                    "ERROR",
                    zone_id,
                )
            )
            fatal = True
        if physical_spaces and last_updated is None:
            issues.append(
                self._issue(
                    "MISSING_LAST_UPDATED",
                    f"Zone {zone_id} has spaces but no valid update timestamp.",
                    "ERROR",
                    zone_id,
                )
            )
            fatal = True

        if sensor_status in ("AVAILABLE", "SIMULATED"):
            if zone_id in sensor_readings:
                sensor_occupied = sensor_readings[zone_id]
                matches_sensor = sensor_occupied == occupied
                zone_sensor_status = sensor_status
                if not matches_sensor:
                    issues.append(
                        self._issue(
                            "SENSOR_MISMATCH",
                            f"Zone {zone_id} sensor occupancy differs from persisted occupancy.",
                            "WARNING",
                            zone_id,
                        )
                    )
                if sensor_occupied > capacity:
                    issues.append(
                        self._issue(
                            "SENSOR_READING_EXCEEDS_CAPACITY",
                            f"Zone {zone_id} sensor reading exceeds configured capacity.",
                            "WARNING",
                            zone_id,
                        )
                    )
            else:
                sensor_occupied = None
                matches_sensor = None
                zone_sensor_status = "MISSING"
                issues.append(
                    self._issue(
                        "SENSOR_READING_MISSING",
                        f"Zone {zone_id} has no sensor observation.",
                        "WARNING",
                        zone_id,
                    )
                )
        else:
            sensor_occupied = None
            matches_sensor = None
            zone_sensor_status = sensor_status

        return (
            {
                "zone_id": zone_id,
                "zone_name": domain_zone.zone_name,
                "total_capacity": capacity,
                "occupied_spaces": occupied,
                "available_spaces": domain_zone.available_spaces,
                "occupancy_percentage": domain_zone.occupancy_percentage(),
                "last_updated": last_updated,
                "zone_status": "ACTIVE" if domain_zone.is_active else "INACTIVE",
                "total_spaces": physical_spaces,
                "sensor_status": zone_sensor_status,
                "sensor_occupied_spaces": sensor_occupied,
                "sensor_matches": matches_sensor,
                "sensor_message": sensor_message,
                "consistency_issues": issues,
            },
            issues,
            fatal,
        )

    def _read_sensor(
        self,
    ) -> tuple[str, str, dict[int, int], list[OccupancyIssue]]:
        if self._sensor_feed is None:
            return (
                "NOT_CONFIGURED",
                "No occupancy sensor feed is configured.",
                {},
                [],
            )
        try:
            readings = self._sensor_feed.get_all_occupancy()
        except OccupancySensorUnavailableError:
            return (
                "UNAVAILABLE",
                "Occupancy sensor readings are unavailable.",
                {},
                [
                    self._issue(
                        "SENSOR_UNAVAILABLE",
                        "Occupancy sensor readings are unavailable.",
                        "WARNING",
                        None,
                    )
                ],
            )
        if not isinstance(readings, Mapping):
            return self._invalid_sensor_snapshot()

        validated: dict[int, int] = {}
        for zone_id, occupied_spaces in readings.items():
            if type(zone_id) is not int or zone_id < 1:
                return self._invalid_sensor_snapshot()
            if type(occupied_spaces) is not int or occupied_spaces < 0:
                return self._invalid_sensor_snapshot()
            validated[zone_id] = occupied_spaces

        status = "SIMULATED" if self._sensor_feed.is_simulated() else "AVAILABLE"
        message = (
            "Simulated sensor readings (test adapter)."
            if status == "SIMULATED"
            else "Sensor observations are available."
        )
        return status, message, validated, []

    def _invalid_sensor_snapshot(
        self,
    ) -> tuple[str, str, dict[int, int], list[OccupancyIssue]]:
        message = "Occupancy sensor returned invalid readings."
        return (
            "INVALID",
            message,
            {},
            [
                self._issue(
                    "INVALID_SENSOR_READING",
                    message,
                    "WARNING",
                    None,
                )
            ],
        )

    def _raise_for_inconsistent_data(self, snapshot: _OccupancySnapshot) -> None:
        if snapshot.has_errors:
            raise OccupancyDataInconsistencyError(snapshot.issues)

    @staticmethod
    def _overall_summary(
        zones: list[dict[str, object]],
    ) -> dict[str, int | float]:
        total_capacity = sum(int(zone["total_capacity"]) for zone in zones)
        occupied_spaces = sum(int(zone["occupied_spaces"]) for zone in zones)
        available_spaces = total_capacity - occupied_spaces
        occupancy_percentage = (
            occupied_spaces / total_capacity * 100 if total_capacity else 0.0
        )
        return {
            "total_capacity": total_capacity,
            "occupied_spaces": occupied_spaces,
            "available_spaces": available_spaces,
            "occupancy_percentage": occupancy_percentage,
        }

    @staticmethod
    def _parse_zone_ids(value: object) -> set[int]:
        if not isinstance(value, str):
            return set()
        try:
            return {int(zone_id) for zone_id in value.split(",")}
        except ValueError:
            return set()

    @staticmethod
    def _format_utc(value: datetime) -> str:
        normalized = value.astimezone(timezone.utc).isoformat()
        return normalized.replace("+00:00", "Z")

    @staticmethod
    def _issue(
        code: str,
        message: str,
        severity: str,
        zone_id: int | None,
    ) -> OccupancyIssue:
        return {
            "code": code,
            "message": message,
            "severity": severity,
            "zone_id": zone_id,
        }


__all__ = [
    "OccupancyDataInconsistencyError",
    "OccupancyPersistenceError",
    "OccupancyService",
    "ZoneNotFoundError",
]
