"""Student class placeholder from Phase 2 Section 11."""

from __future__ import annotations

from abc import abstractmethod
from typing import ClassVar, TYPE_CHECKING

from app.models.user import User

if TYPE_CHECKING:
    from app.models.permit import Permit


class Student(User):
    """Student-specific user contract; owned by the authentication team."""

    __implementation_status__: ClassVar[str] = "NOT_IMPLEMENTED"

    student_id: str

    @abstractmethod
    def apply_permit(self) -> Permit:
        raise NotImplementedError("Student permit application is not implemented.")

    @abstractmethod
    def renew_permit(self, permit_id: str) -> bool:
        raise NotImplementedError("Student permit renewal is not implemented.")
