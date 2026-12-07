"""Immutable result contract returned by Gate authorization decisions."""

from dataclasses import dataclass
from datetime import datetime
import math

from app.models.exceptions import InvalidAuthorizationData


@dataclass(frozen=True, slots=True)
class GateDecision:
    """Predictable validation result shared by different token types."""

    allowed: bool
    reason: str
    auth_type: str | None = None
    expires_at: datetime | None = None
    zone_id: int | None = None
    latency_ms: float | None = None

    def __post_init__(self) -> None:
        if type(self.allowed) is not bool:
            raise InvalidAuthorizationData("allowed must be a boolean.")
        if not isinstance(self.reason, str):
            raise InvalidAuthorizationData("reason must be a string.")
        if self.auth_type is not None and not isinstance(self.auth_type, str):
            raise InvalidAuthorizationData("auth_type must be a string or None.")
        if self.expires_at is not None and not isinstance(self.expires_at, datetime):
            raise InvalidAuthorizationData("expires_at must be a datetime or None.")
        if self.zone_id is not None and type(self.zone_id) is not int:
            raise InvalidAuthorizationData("zone_id must be an integer or None.")
        if self.latency_ms is not None:
            if isinstance(self.latency_ms, bool) or not isinstance(
                self.latency_ms, (int, float)
            ):
                raise InvalidAuthorizationData("latency_ms must be a number or None.")
            if not math.isfinite(self.latency_ms) or self.latency_ms < 0:
                raise InvalidAuthorizationData(
                    "latency_ms must be finite and non-negative."
                )
            object.__setattr__(self, "latency_ms", float(self.latency_ms))

    def to_dict(self) -> dict[str, object]:
        """Serialize this result with a stable, JSON-compatible shape."""
        return {
            "allowed": self.allowed,
            "reason": self.reason,
            "auth_type": self.auth_type,
            "expires_at": (
                self.expires_at.isoformat() if self.expires_at is not None else None
            ),
            "zone_id": self.zone_id,
            "latency_ms": self.latency_ms,
        }
