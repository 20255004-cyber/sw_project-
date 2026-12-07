"""Parking-space domain object from the Phase 2 class model."""

from collections.abc import Mapping
from datetime import datetime, timezone
from enum import Enum

from app.models._timestamps import format_sqlite_timestamp, parse_timestamp
from app.models.exceptions import InvalidParkingSpaceState
from app.models.plate_normalization import (
    InvalidPlateNumber,
    normalize_plate_number,
)


class ParkingSpaceStatus(str, Enum):
    """Statuses stored by the shared parking_spaces table."""

    AVAILABLE = "Available"
    OCCUPIED = "Occupied"


class ParkingSpace:
    """An individual parking space with guarded occupy/release transitions."""

    __slots__ = (
        "_space_id",
        "_zone_id",
        "_space_number",
        "_status",
        "_current_plate",
        "_updated_at",
    )

    def __init__(
        self,
        space_id: int | None,
        zone_id: int,
        space_number: str,
        status: ParkingSpaceStatus | str = ParkingSpaceStatus.AVAILABLE,
        current_plate: str | None = None,
        updated_at: datetime | str | None = None,
    ) -> None:
        if space_id is not None and (type(space_id) is not int or space_id < 1):
            raise InvalidParkingSpaceState(
                "space_id must be a positive integer or None."
            )
        if type(zone_id) is not int or zone_id < 1:
            raise InvalidParkingSpaceState("zone_id must be a positive integer.")
        if not isinstance(space_number, str) or not space_number.strip():
            raise InvalidParkingSpaceState("space_number must be non-empty.")
        try:
            normalized_status = ParkingSpaceStatus(status)
        except (TypeError, ValueError) as error:
            raise InvalidParkingSpaceState(
                "status must be Available or Occupied."
            ) from error

        self._space_id = space_id
        self._zone_id = zone_id
        self._space_number = space_number.strip()
        self._status = normalized_status
        self._current_plate = self._normalize_plate(current_plate)
        self._updated_at = self._parse_updated_at(updated_at)
        self._validate_occupancy()

    @staticmethod
    def _normalize_plate(plate_number: str | None) -> str | None:
        if plate_number is None:
            return None
        try:
            return normalize_plate_number(plate_number)
        except InvalidPlateNumber as error:
            raise InvalidParkingSpaceState(
                "An occupied space requires a valid plate number."
            ) from error

    @staticmethod
    def _parse_updated_at(value: datetime | str | None) -> datetime:
        if value is None:
            return datetime.now(timezone.utc)
        try:
            return parse_timestamp(value, "updated_at")
        except ValueError as error:
            raise InvalidParkingSpaceState(str(error)) from error

    def _validate_occupancy(self) -> None:
        consistent = (
            self._status is ParkingSpaceStatus.AVAILABLE
            and self._current_plate is None
        ) or (
            self._status is ParkingSpaceStatus.OCCUPIED
            and self._current_plate is not None
        )
        if not consistent:
            raise InvalidParkingSpaceState(
                "Available spaces must have no plate; occupied spaces require one."
            )

    @property
    def space_id(self) -> int | None:
        return self._space_id

    @property
    def zone_id(self) -> int:
        return self._zone_id

    @property
    def space_number(self) -> str:
        return self._space_number

    @property
    def status(self) -> ParkingSpaceStatus:
        return self._status

    @property
    def current_plate(self) -> str | None:
        return self._current_plate

    @property
    def updated_at(self) -> datetime:
        return self._updated_at

    def occupy(self, plate_number: str) -> None:
        if self.is_occupied():
            raise InvalidParkingSpaceState("Cannot occupy an already occupied space.")
        normalized_plate = self._normalize_plate(plate_number)
        if normalized_plate is None:
            raise InvalidParkingSpaceState(
                "An occupied space requires a non-empty plate number."
            )
        self._current_plate = normalized_plate
        self._status = ParkingSpaceStatus.OCCUPIED
        self._updated_at = datetime.now(timezone.utc)

    def release(self) -> None:
        if self.is_available():
            raise InvalidParkingSpaceState("Cannot release an available space.")
        self._current_plate = None
        self._status = ParkingSpaceStatus.AVAILABLE
        self._updated_at = datetime.now(timezone.utc)

    def is_available(self) -> bool:
        return self._status is ParkingSpaceStatus.AVAILABLE

    def is_occupied(self) -> bool:
        return self._status is ParkingSpaceStatus.OCCUPIED

    def to_record(self) -> dict[str, object]:
        """Return values using the shared parking_spaces column names."""
        if self._current_plate is not None:
            # A historical value can be loaded for display, but cannot be
            # written back through the current strict application contract.
            try:
                plate = normalize_plate_number(self._current_plate)
            except InvalidPlateNumber as error:
                raise InvalidParkingSpaceState(
                    "An occupied space cannot be saved with an invalid plate."
                ) from error
        else:
            plate = None
        return {
            "space_id": self._space_id,
            "zone_id": self._zone_id,
            "space_number": self._space_number,
            "status": self._status.value,
            "current_plate": plate,
            "updated_at": format_sqlite_timestamp(self._updated_at),
        }

    @classmethod
    def from_record(cls, record: Mapping[str, object]) -> "ParkingSpace":
        """Build a parking space from a repository dictionary."""
        try:
            raw_space_id = record["space_id"]
            raw_zone_id = record["zone_id"]
            raw_space_number = record["space_number"]
            raw_status = record["status"]
            raw_plate = record["current_plate"]
            raw_updated_at = record["updated_at"]
        except KeyError as error:
            raise InvalidParkingSpaceState(
                "Space record is missing a required column."
            ) from error
        if raw_space_id is not None and type(raw_space_id) is not int:
            raise InvalidParkingSpaceState("space_id must be an integer or None.")
        if type(raw_zone_id) is not int:
            raise InvalidParkingSpaceState("zone_id must be an integer.")
        if not isinstance(raw_space_number, str) or not isinstance(raw_status, str):
            raise InvalidParkingSpaceState("Space record has invalid number or status.")
        if raw_plate is not None and not isinstance(raw_plate, str):
            raise InvalidParkingSpaceState("current_plate must be a string or None.")
        if not isinstance(raw_updated_at, (str, datetime)):
            raise InvalidParkingSpaceState("updated_at must be a timestamp.")
        try:
            return cls(
                space_id=raw_space_id,
                zone_id=raw_zone_id,
                space_number=raw_space_number,
                status=raw_status,
                current_plate=raw_plate,
                updated_at=raw_updated_at,
            )
        except InvalidParkingSpaceState:
            if raw_status != ParkingSpaceStatus.OCCUPIED.value or not raw_plate:
                raise
            # Permit read-only access to an occupied legacy row. Any attempt
            # to serialize it as a new write still passes through to_record().
            try:
                normalize_plate_number(raw_plate)
            except InvalidPlateNumber:
                legacy_space = cls(
                    space_id=raw_space_id,
                    zone_id=raw_zone_id,
                    space_number=raw_space_number,
                    status=raw_status,
                    current_plate="AAA000",
                    updated_at=raw_updated_at,
                )
                legacy_space._current_plate = raw_plate
                return legacy_space
            raise
