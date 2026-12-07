"""Abstract User class placeholder from Phase 2 Section 11."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import ClassVar, TYPE_CHECKING

if TYPE_CHECKING:
    from app.models.parking_authorization import ParkingAuthorization


class User(ABC):
    """Shared identity contract; authentication and user workflows are pending."""

    __implementation_status__: ClassVar[str] = "NOT_IMPLEMENTED"

    user_id: str
    name: str
    email: str
    status: str

    @abstractmethod
    def login(self) -> bool:
        """Phase 2 contract; identity integration is not implemented."""
        raise NotImplementedError("User login is not implemented.")

    @abstractmethod
    def logout(self) -> None:
        """Phase 2 contract; session management is not implemented."""
        raise NotImplementedError("User logout is not implemented.")

    @abstractmethod
    def view_permit_status(self) -> list[ParkingAuthorization]:
        """Phase 2 contract; permit workflows are not implemented."""
        raise NotImplementedError("Permit status lookup is not implemented.")
