"""GateBarrierSystem external integration contract from Phase 2."""

from abc import ABC, abstractmethod
from typing import ClassVar


class GateBarrierSystem(ABC):
    """External barrier port; the current Gate uses GateHardwareController."""

    __implementation_status__: ClassVar[str] = "NOT_IMPLEMENTED"

    @abstractmethod
    def open_gate(self) -> None:
        raise NotImplementedError("Physical gate integration is not configured.")

    @abstractmethod
    def close_gate(self) -> None:
        raise NotImplementedError("Physical gate integration is not configured.")
