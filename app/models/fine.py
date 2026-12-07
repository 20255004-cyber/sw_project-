"""Fine class placeholder from Phase 2 Section 11."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import ClassVar, TYPE_CHECKING

if TYPE_CHECKING:
    from app.models.appeal import Appeal


class Fine(ABC):
    """Fine lifecycle contract; payment and appeal workflows are pending."""

    __implementation_status__: ClassVar[str] = "NOT_IMPLEMENTED"

    fine_id: str
    amount: float
    status: str
    issue_date: str

    @abstractmethod
    def pay(self) -> bool:
        raise NotImplementedError("Fine payment is not implemented.")

    @abstractmethod
    def submit_appeal(self, reason: str) -> Appeal:
        raise NotImplementedError("Fine appeals are not implemented.")
