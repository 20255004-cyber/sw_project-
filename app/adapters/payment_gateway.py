"""PaymentGateway external integration contract from Phase 2."""

from abc import ABC, abstractmethod
from decimal import Decimal
from typing import ClassVar


class PaymentGateway(ABC):
    """Payment-provider port shared by permit and fine workflows."""

    __implementation_status__: ClassVar[str] = "NOT_IMPLEMENTED"

    @abstractmethod
    def process_payment(self, amount: Decimal) -> bool:
        raise NotImplementedError("Payment processing is not configured.")
