"""Parking-zone domain object from the Phase 2 class model."""

import json
from collections.abc import Iterable, Mapping

from app.models.exceptions import (
    InvalidParkingZone,
    ParkingCapacityExceeded,
)


class ParkingZone:
    """A zone's capacity, allowed role set, and current occupancy snapshot."""

    __slots__ = (
        "_zone_id",
        "_zone_name",
        "_total_capacity",
        "_allowed_roles",
        "_is_active",
        "_occupied_spaces",
    )

    def __init__(
        self,
        zone_id: int | None,
        zone_name: str,
        total_capacity: int,
        allowed_roles: Iterable[str] = (),
        is_active: bool = True,
        occupied_spaces: int = 0,
    ) -> None:
        if zone_id is not None and (type(zone_id) is not int or zone_id < 1):
            raise InvalidParkingZone("zone_id must be a positive integer or None.")
        if not isinstance(zone_name, str) or not zone_name.strip():
            raise InvalidParkingZone("zone_name must be a non-empty string.")
        if type(total_capacity) is not int:
            raise InvalidParkingZone("total_capacity must be an integer.")
        if total_capacity < 0:
            raise ParkingCapacityExceeded("total_capacity cannot be negative.")
        if type(occupied_spaces) is not int:
            raise InvalidParkingZone("occupied_spaces must be an integer.")
        if occupied_spaces < 0:
            raise ParkingCapacityExceeded("occupied_spaces cannot be negative.")
        if occupied_spaces > total_capacity:
            raise ParkingCapacityExceeded(
                "occupied_spaces cannot exceed total_capacity."
            )
        if type(is_active) is not bool:
            raise InvalidParkingZone("is_active must be a boolean.")
        if isinstance(allowed_roles, str):
            raise InvalidParkingZone("allowed_roles must be an iterable of role names.")

        try:
            role_values = tuple(allowed_roles)
        except TypeError as error:
            raise InvalidParkingZone(
                "allowed_roles must be an iterable of role names."
            ) from error
        if any(not isinstance(role, str) or not role.strip() for role in role_values):
            raise InvalidParkingZone("allowed_roles cannot contain blank role names.")
        roles = frozenset(role.strip() for role in role_values)

        self._zone_id = zone_id
        self._zone_name = zone_name.strip()
        self._total_capacity = total_capacity
        self._allowed_roles = roles
        self._is_active = is_active
        self._occupied_spaces = occupied_spaces

    @property
    def zone_id(self) -> int | None:
        return self._zone_id

    @property
    def zone_name(self) -> str:
        return self._zone_name

    @property
    def total_capacity(self) -> int:
        return self._total_capacity

    @property
    def allowed_roles(self) -> frozenset[str]:
        return self._allowed_roles

    @property
    def is_active(self) -> bool:
        return self._is_active

    @property
    def occupied_spaces(self) -> int:
        return self._occupied_spaces

    @property
    def available_spaces(self) -> int:
        return self._total_capacity - self._occupied_spaces

    def occupancy_percentage(self) -> float:
        """Return the occupied share of configured capacity, from 0 to 100."""
        if self._total_capacity == 0:
            return 0.0
        return self._occupied_spaces / self._total_capacity * 100

    def allows_role(self, role: str) -> bool:
        """Return whether an active zone explicitly permits this role."""
        return (
            self._is_active
            and isinstance(role, str)
            and role.strip() in self._allowed_roles
        )

    def is_role_allowed(self, role: str) -> bool:
        """Compatibility alias for :meth:`allows_role`."""
        return self.allows_role(role)

    def has_capacity(self) -> bool:
        """Return whether configured capacity remains, regardless of active state."""
        return self.available_spaces > 0

    def has_available_capacity(self) -> bool:
        """Compatibility alias for :meth:`has_capacity`."""
        return self.has_capacity()

    def to_record(self) -> dict[str, object]:
        """Return values using the shared parking_zones schema column names."""
        return {
            "zone_id": self._zone_id,
            "zone_name": self._zone_name,
            "total_capacity": self._total_capacity,
            "allowed_roles": json.dumps(sorted(self._allowed_roles)),
            "is_active": int(self._is_active),
        }

    @classmethod
    def from_record(
        cls,
        record: Mapping[str, object],
        occupied_spaces: int = 0,
    ) -> "ParkingZone":
        """Build a zone from a repository dictionary and occupancy snapshot."""
        try:
            raw_roles = record["allowed_roles"]
            raw_active = record["is_active"]
            raw_zone_id = record["zone_id"]
            raw_name = record["zone_name"]
            raw_capacity = record["total_capacity"]
        except KeyError as error:
            raise InvalidParkingZone(
                "Zone record is missing a required column."
            ) from error
        if isinstance(raw_roles, str):
            try:
                raw_roles = json.loads(raw_roles)
            except json.JSONDecodeError as error:
                raise InvalidParkingZone(
                    "allowed_roles must contain a JSON list of role names."
                ) from error
        if not isinstance(raw_roles, (list, tuple, set, frozenset)):
            raise InvalidParkingZone(
                "allowed_roles must contain a JSON list of role names."
            )

        if type(raw_active) is int and raw_active in (0, 1):
            raw_active = bool(raw_active)
        if type(raw_active) is not bool:
            raise InvalidParkingZone("is_active must be stored as 0 or 1.")

        if raw_zone_id is not None and type(raw_zone_id) is not int:
            raise InvalidParkingZone("zone_id must be an integer or None.")
        if not isinstance(raw_name, str) or type(raw_capacity) is not int:
            raise InvalidParkingZone("Zone record has invalid name or capacity.")
        return cls(
            zone_id=raw_zone_id,
            zone_name=raw_name,
            total_capacity=raw_capacity,
            allowed_roles=raw_roles,
            is_active=raw_active,
            occupied_spaces=occupied_spaces,
        )
