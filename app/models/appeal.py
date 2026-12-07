"""Appeal class placeholder from Phase 2 Section 11."""

from abc import ABC, abstractmethod
from typing import ClassVar


class Appeal(ABC):
    """Appeals workflow contract; owned by Kareem."""

    __implementation_status__: ClassVar[str] = "NOT_IMPLEMENTED"

    appeal_id: str
    reason: str
    status: str
    submitted_at: str

    @abstractmethod
    def submit(self) -> None:
        raise NotImplementedError("Appeal submission is not implemented.")

    @abstractmethod
    def review(self) -> None:
        raise NotImplementedError("Appeal review is not implemented.")
