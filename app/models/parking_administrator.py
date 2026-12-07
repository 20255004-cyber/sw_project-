"""ParkingAdministrator class placeholder from Phase 2 Section 11."""

from __future__ import annotations

from abc import abstractmethod
from typing import ClassVar, TYPE_CHECKING

from app.models.user import User

if TYPE_CHECKING:
    from app.models.fine import Fine
    from app.models.permit import Permit


class ParkingAdministrator(User):
    """Administrator contract; approval workflows remain unimplemented."""

    __implementation_status__: ClassVar[str] = "NOT_IMPLEMENTED"

    admin_id: str

    @abstractmethod
    def approve_permit(self, permit: Permit) -> bool:
        """Pythonic spelling of the source diagram's ``approvaPermit``."""
        raise NotImplementedError("Permit approval is not implemented.")

    @abstractmethod
    def reject_permit(self, permit: Permit, reason: str) -> None:
        raise NotImplementedError("Permit rejection is not implemented.")

    @abstractmethod
    def manage_fine(self, fine: Fine) -> None:
        raise NotImplementedError("Fine administration is not implemented.")

    @abstractmethod
    def manage_user(self, user: User) -> None:
        raise NotImplementedError("User administration is not implemented.")
