"""VisitorPass class placeholder from Phase 2 Section 11."""

from abc import abstractmethod
from datetime import date
from typing import ClassVar

from app.models.parking_authorization import ParkingAuthorization


class VisitorPass(ParkingAuthorization):
    """Visitor-pass contract; issuance and activation are not implemented."""

    __implementation_status__: ClassVar[str] = "NOT_IMPLEMENTED"

    visitor_id: str
    host_id: str
    valid_date: date

    @abstractmethod
    def activate(self) -> None:
        raise NotImplementedError("Visitor-pass activation is not implemented.")

    @abstractmethod
    def deactivate(self) -> None:
        raise NotImplementedError("Visitor-pass deactivation is not implemented.")
