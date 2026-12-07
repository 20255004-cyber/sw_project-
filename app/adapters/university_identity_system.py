"""UniversityIdentitySystem external integration contract from Phase 2."""

from abc import ABC, abstractmethod
from typing import Any, ClassVar


class UniversityIdentitySystem(ABC):
    """Identity-provider port; no university authentication is connected."""

    __implementation_status__: ClassVar[str] = "NOT_IMPLEMENTED"

    @abstractmethod
    def authenticate(self, user_id: str) -> bool:
        raise NotImplementedError("University authentication is not configured.")

    @abstractmethod
    def get_user_details(self, user_id: str) -> Any:
        """The UML references UserData but defines no corresponding class."""
        raise NotImplementedError("University user lookup is not configured.")
