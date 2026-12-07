"""Permit class placeholder from Phase 2 Section 11."""

from abc import abstractmethod
from typing import ClassVar

from app.models.parking_authorization import ParkingAuthorization


class Permit(ParkingAuthorization):
    """Permit persistence and lifecycle contract; owned by Mostafa."""

    __implementation_status__: ClassVar[str] = "NOT_IMPLEMENTED"

    permit_type: str
    zone_id: str
    payment_status: str

    @abstractmethod
    def renew(self) -> bool:
        raise NotImplementedError("Permit renewal is not implemented.")

    @abstractmethod
    def revoke(self) -> None:
        raise NotImplementedError("Permit revocation is not implemented.")
