"""StaffMember class placeholder from Phase 2 Section 11."""

from __future__ import annotations

from abc import abstractmethod
from typing import ClassVar, TYPE_CHECKING

from app.models.user import User

if TYPE_CHECKING:
    from app.models.permit import Permit
    from app.models.visitor import Visitor
    from app.models.visitor_pass import VisitorPass


class StaffMember(User):
    """Staff-specific user contract; owned by the authentication team."""

    __implementation_status__: ClassVar[str] = "NOT_IMPLEMENTED"

    staff_id: str

    @abstractmethod
    def apply_permit(self) -> Permit:
        raise NotImplementedError("Staff permit application is not implemented.")

    @abstractmethod
    def register_visitor(self, visitor: Visitor) -> VisitorPass:
        raise NotImplementedError("Visitor registration is not implemented.")
