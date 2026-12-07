"""SecurityOfficer class placeholder from Phase 2 Section 11."""

from __future__ import annotations

from abc import abstractmethod
from typing import ClassVar, TYPE_CHECKING

from app.models.user import User

if TYPE_CHECKING:
    from app.models.vehicle import Vehicle
    from app.models.violation import Violation


class SecurityOfficer(User):
    """Officer contract; violation workflows are owned by the enforcement team."""

    __implementation_status__: ClassVar[str] = "NOT_IMPLEMENTED"

    officer_id: str

    @abstractmethod
    def record_violation(self, vehicle: Vehicle, violation_type: str) -> Violation:
        raise NotImplementedError("Violation recording is not implemented.")

    @abstractmethod
    def verify_authorization(self, vehicle: Vehicle) -> bool:
        raise NotImplementedError("Officer authorization checks are not implemented.")
