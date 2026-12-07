"""ParkingSensorSystem external integration contract from Phase 2."""

from abc import ABC, abstractmethod
from typing import ClassVar


class ParkingSensorSystem(ABC):
    """Per-space sensor port; it is not wired to current occupancy services."""

    __implementation_status__: ClassVar[str] = "NOT_IMPLEMENTED"

    @abstractmethod
    def get_space_status(self, space_id: str) -> str:
        raise NotImplementedError("Parking-sensor integration is not configured.")
