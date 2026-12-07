"""In-memory Gate adapters for isolated tests; not production integrations."""

from collections.abc import Iterable, Mapping
from datetime import datetime
import hashlib
import hmac
from threading import RLock

from app.models import (
    AuthorizableToken,
    AuthorizationLookup,
    GateHardwareController,
    InvalidAuthorizationData,
    InvalidPlateNumber,
    OccupancySensorUnavailableError,
    OccupancySensorFeed,
    normalize_plate_number,
)


class MockAuthorizationToken(AuthorizableToken):
    """Configurable fictional authorization used only by Gate tests."""

    def __init__(
        self,
        token_id: str,
        plate_number: str,
        zone_id: int | None,
        roles: Iterable[str],
        valid: bool = True,
        expires_at: datetime | None = None,
        authorization_type: str = "MOCK",
    ) -> None:
        self._token_id = token_id
        self._plate_number = plate_number
        self._zone_id = zone_id
        self._roles = frozenset(roles)
        self._valid = valid
        self._expires_at = expires_at
        self._authorization_type = authorization_type

    @property
    def token_id(self) -> str:
        return self._token_id

    @property
    def plate_number(self) -> str:
        return self._plate_number

    def is_valid(self) -> bool:
        return self._valid

    def get_authorized_zone(self) -> int | None:
        return self._zone_id

    def get_authorized_roles(self) -> frozenset[str]:
        return self._roles

    def get_expiration(self) -> datetime | None:
        return self._expires_at

    def get_authorization_type(self) -> str:
        return self._authorization_type


class MockAuthorizationLookup(AuthorizationLookup):
    """Resolve fictional plate or hashed in-memory QR credentials."""

    def __init__(
        self,
        authorizations: Iterable[
            tuple[MockAuthorizationToken, str | None]
        ] = (),
    ) -> None:
        self._plate_authorizations: dict[str, list[MockAuthorizationToken]] = {}
        self._qr_authorizations: dict[bytes, MockAuthorizationToken] = {}
        for token, qr_token in authorizations:
            self.add_authorization(token, qr_token)

    def add_authorization(
        self,
        token: MockAuthorizationToken,
        qr_token: str | None = None,
    ) -> None:
        try:
            plate_key = normalize_plate_number(token.plate_number)
        except InvalidPlateNumber as error:
            raise InvalidAuthorizationData(
                "A mock authorization requires a valid plate number."
            ) from error
        self._plate_authorizations.setdefault(plate_key, []).append(token)
        if qr_token is not None:
            if not qr_token:
                raise InvalidAuthorizationData("A mock QR token cannot be empty.")
            token_hash = hashlib.sha256(qr_token.encode("utf-8")).digest()
            self._qr_authorizations[token_hash] = token

    def is_simulated(self) -> bool:
        return True

    def find_authorization(
        self,
        plate_number: str | None,
        qr_token: str | None,
        zone_id: int,
    ) -> AuthorizableToken | None:
        if type(zone_id) is not int or zone_id < 1:
            raise InvalidAuthorizationData("zone_id must be a positive integer.")
        if plate_number is not None and qr_token is not None:
            raise InvalidAuthorizationData(
                "Provide a plate number or a QR token, not both."
            )
        if plate_number is not None:
            try:
                plate_key = normalize_plate_number(plate_number)
            except InvalidPlateNumber as error:
                raise InvalidAuthorizationData(str(error)) from error
            candidates = self._plate_authorizations.get(plate_key, [])
            return next(
                (
                    token
                    for token in candidates
                    if token.get_authorized_zone() == zone_id
                ),
                candidates[0] if candidates else None,
            )
        if qr_token is not None:
            if not qr_token:
                raise InvalidAuthorizationData("qr_token cannot be empty.")
            candidate_hash = hashlib.sha256(qr_token.encode("utf-8")).digest()
            for token_hash, token in self._qr_authorizations.items():
                if hmac.compare_digest(candidate_hash, token_hash):
                    return token
        return None


class MockGateHardwareController(GateHardwareController):
    """In-memory barrier tracking state and requested operations."""

    def __init__(self) -> None:
        self._is_open = False
        self.open_count = 0
        self.close_count = 0
        self.fail_open = False
        self.fail_close = False
        self.fail_status = False
        self.suppress_open_state = False

    def is_simulated(self) -> bool:
        return True

    def open_barrier(self) -> None:
        self.open_count += 1
        if self.fail_open:
            raise RuntimeError("Mock barrier open failure.")
        if not self.suppress_open_state:
            self._is_open = True

    def close_barrier(self) -> None:
        self.close_count += 1
        if self.fail_close:
            raise RuntimeError("Mock barrier close failure.")
        self._is_open = False

    def get_barrier_status(self) -> bool:
        if self.fail_status:
            raise RuntimeError("Mock barrier status failure.")
        return self._is_open


class MockOccupancySensorFeed(OccupancySensorFeed):
    """Read-only in-memory occupancy readings for integration tests."""

    def __init__(self, readings: Mapping[int, int] | None = None) -> None:
        self._readings: dict[int, int] = {}
        self._lock = RLock()
        self._available = True
        self.set_all_occupancy(readings or {})

    def is_simulated(self) -> bool:
        return True

    def get_zone_occupancy(self, zone_id: int) -> int:
        with self._lock:
            self._ensure_available()
            return self._readings.get(zone_id, 0)

    def get_all_occupancy(self) -> Mapping[int, int]:
        with self._lock:
            self._ensure_available()
            return dict(self._readings)

    def set_zone_occupancy(self, zone_id: int, occupied_spaces: int) -> None:
        if type(zone_id) is not int or zone_id < 1:
            raise ValueError("zone_id must be a positive integer.")
        if type(occupied_spaces) is not int or occupied_spaces < 0:
            raise ValueError("occupied_spaces must be a non-negative integer.")
        with self._lock:
            self._readings[zone_id] = occupied_spaces

    def set_all_occupancy(self, readings: Mapping[int, int]) -> None:
        validated: dict[int, int] = {}
        for zone_id, occupied_spaces in readings.items():
            if type(zone_id) is not int or zone_id < 1:
                raise ValueError("All zone IDs must be positive integers.")
            if type(occupied_spaces) is not int or occupied_spaces < 0:
                raise ValueError(
                    "All occupancy readings must be non-negative integers."
                )
            validated[zone_id] = occupied_spaces
        with self._lock:
            self._readings = validated

    def set_available(self, available: bool) -> None:
        if type(available) is not bool:
            raise ValueError("available must be a boolean.")
        with self._lock:
            self._available = available

    def set_unavailable(self, unavailable: bool = True) -> None:
        if type(unavailable) is not bool:
            raise ValueError("unavailable must be a boolean.")
        self.set_available(not unavailable)

    def _ensure_available(self) -> None:
        if not self._available:
            raise OccupancySensorUnavailableError(
                "The mock occupancy sensor is unavailable."
            )


__all__ = [
    "MockAuthorizationLookup",
    "MockAuthorizationToken",
    "MockGateHardwareController",
    "MockOccupancySensorFeed",
]
