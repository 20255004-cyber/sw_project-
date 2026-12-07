"""Violation class placeholder from Phase 2 Section 11."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import ClassVar, TYPE_CHECKING


class Violation(ABC):
    """Enforcement record contract; owned by Kareem."""

    __implementation_status__: ClassVar[str] = "NOT_IMPLEMENTED"

    violation_id: str
    violation_type: str
    date_time: str
    status: str
    vehicle_id: str

    @abstractmethod
    def record(self) -> None:
        raise NotImplementedError("Violation persistence is not implemented.")

    @abstractmethod
    def notify_owner(self) -> None:
        raise NotImplementedError("Owner notifications are not implemented.")
