"""Abstract ParkingAuthorization contract from Phase 2 Section 11."""

from abc import ABC, abstractmethod
from datetime import date
from typing import ClassVar


class ParkingAuthorization(ABC):
    """Base contract for permit and visitor-pass authorization records."""

    __implementation_status__: ClassVar[str] = "NOT_IMPLEMENTED"

    authorization_id: str
    issue_date: date
    expiry_date: date
    status: str
    qr_code: str

    @abstractmethod
    def is_valid(self, current_date: date) -> bool:
        raise NotImplementedError("Authorization validation is not implemented.")

    @abstractmethod
    def generate_qr_code(self) -> str:
        raise NotImplementedError("QR generation is not implemented.")
