"""Visitor class placeholder from Phase 2 Section 11."""

from __future__ import annotations

from abc import abstractmethod
from typing import ClassVar, TYPE_CHECKING

from app.models.user import User

if TYPE_CHECKING:
    from app.models.visitor_pass import VisitorPass


class Visitor(User):
    """Visitor identity contract; pass issuance is owned by the visitor team."""

    __implementation_status__: ClassVar[str] = "NOT_IMPLEMENTED"

    visitor_id: str
    host_user_id: str

    @abstractmethod
    def request_visitor_pass(self) -> VisitorPass:
        raise NotImplementedError("Visitor pass requests are not implemented.")

    @abstractmethod
    def view_pass_status(self) -> str:
        raise NotImplementedError("Visitor pass status is not implemented.")
