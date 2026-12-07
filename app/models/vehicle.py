"""Vehicle class placeholder from Phase 2 Section 11."""

from abc import ABC, abstractmethod
from typing import ClassVar


class Vehicle(ABC):
    """Vehicle model contract; registration is owned by Lina."""

    __implementation_status__: ClassVar[str] = "NOT_IMPLEMENTED"

    vehicle_id: str
    plate_number: str
    model: str
    owner_id: str

    @abstractmethod
    def register(self) -> bool:
        raise NotImplementedError("Vehicle registration is not implemented.")

    @abstractmethod
    def is_authorized(self) -> bool:
        raise NotImplementedError("Vehicle authorization is not implemented.")
