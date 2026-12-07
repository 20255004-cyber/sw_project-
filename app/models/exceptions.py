"""Domain-specific validation errors for SCPPMS contracts."""


class InvalidParkingZone(ValueError):
    """Raised when zone data violates its domain invariants."""


class ParkingCapacityExceeded(ValueError):
    """Raised when occupancy is outside a zone's configured capacity."""


class InvalidParkingSpaceState(ValueError):
    """Raised for invalid parking-space data or state transitions."""


class InvalidGateEntry(ValueError):
    """Raised when a gate event does not satisfy its persistence contract."""


class InvalidAuthorizationData(ValueError):
    """Raised when shared authorization result data is invalid."""


class OccupancySensorUnavailableError(RuntimeError):
    """Raised when the occupancy sensor feed has no current observation."""
