"""Focused abstractions for future Gate and occupancy integrations.

These contracts support OCP by allowing new token types without changing Gate
consumers, LSP by requiring implementations to honor the declared return types,
ISP by keeping hardware, lookup, and sensor responsibilities separate, and DIP
by letting future Gate services depend on abstractions rather than adapters.
"""

from abc import ABC, abstractmethod
from collections.abc import Mapping
from datetime import datetime

from app.models.exceptions import InvalidAuthorizationData


class AuthorizableToken(ABC):
    """Read-only authorization data shared by future permit and visitor tokens."""

    @property
    @abstractmethod
    def token_id(self) -> str:
        """Return the opaque identifier for this credential."""
        raise NotImplementedError

    @property
    @abstractmethod
    def plate_number(self) -> str:
        """Return the vehicle plate bound to this credential."""
        raise NotImplementedError

    @abstractmethod
    def is_valid(self) -> bool:
        """Return whether the implementation considers this credential valid."""
        raise NotImplementedError

    @abstractmethod
    def get_authorized_zone(self) -> int | None:
        """Return the authorized database zone ID, if zone-scoped."""
        raise NotImplementedError

    @abstractmethod
    def get_authorized_roles(self) -> frozenset[str]:
        """Return the immutable set of roles authorized by this credential."""
        raise NotImplementedError

    @abstractmethod
    def get_expiration(self) -> datetime | None:
        """Return the expiration instant, or None for a non-expiring token."""
        raise NotImplementedError

    def get_authorization_type(self) -> str | None:
        """Return a descriptive credential type when the adapter knows it.

        This non-abstract extension preserves compatibility with existing
        token implementations that do not distinguish credential types.
        """
        return None


class AuthorizationLookup(ABC):
    """Resolve plate-based or QR-based authorization without token coupling."""

    def is_simulated(self) -> bool:
        """Return whether this lookup uses fictional or test data."""
        return False

    @abstractmethod
    def find_authorization(
        self,
        plate_number: str | None,
        qr_token: str | None,
        zone_id: int,
    ) -> AuthorizableToken | None:
        """Return a compatible token, None when no match exists.

        Implementations should raise InvalidAuthorizationData when supplied
        lookup values are malformed. At least one of plate_number or qr_token
        must be provided by a concrete lookup implementation.
        """
        raise NotImplementedError


class GateHardwareController(ABC):
    """Software-only contract for a future barrier controller adapter."""

    def is_simulated(self) -> bool:
        """Return whether this controller simulates physical hardware."""
        return False

    @abstractmethod
    def open_barrier(self) -> None:
        """Request barrier opening."""
        raise NotImplementedError

    @abstractmethod
    def close_barrier(self) -> None:
        """Request barrier closing."""
        raise NotImplementedError

    @abstractmethod
    def get_barrier_status(self) -> bool:
        """Return True when the barrier is open, otherwise False."""
        raise NotImplementedError


class OccupancySensorFeed(ABC):
    """Read-only contract for cached physical or simulated sensor readings.

    Implementations must not perform sensor-network calls in these getters.
    A real adapter should refresh its local snapshot asynchronously.
    """

    def is_simulated(self) -> bool:
        """Return whether this feed is a test or simulated source."""
        return False

    @abstractmethod
    def get_zone_occupancy(self, zone_id: int) -> int:
        """Return the observed occupied-space count for one zone."""
        raise NotImplementedError

    @abstractmethod
    def get_all_occupancy(self) -> Mapping[int, int]:
        """Return observed occupied-space counts keyed by zone ID."""
        raise NotImplementedError


__all__ = [
    "AuthorizableToken",
    "AuthorizationLookup",
    "GateHardwareController",
    "InvalidAuthorizationData",
    "OccupancySensorFeed",
]
