"""Persistable Gate-entry event record from the Phase 2 class model."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
import math

from app.models._timestamps import format_sqlite_timestamp, parse_timestamp
from app.models.exceptions import InvalidGateEntry
from app.models.plate_normalization import (
    InvalidPlateNumber,
    normalize_plate_number,
)


class GateEventType(str, Enum):
    """Event values accepted by the shared gate_entries table."""

    ENTRY = "ENTRY"
    EXIT = "EXIT"


class GateOutcome(str, Enum):
    """Decision values accepted by the shared gate_entries table."""

    GRANTED = "GRANTED"
    DENIED = "DENIED"


@dataclass(frozen=True, slots=True)
class GateEntry:
    """Validated gate attempt record compatible with ``gate_entries``."""

    plate_number: str | None
    zone_id: int | None
    event_type: GateEventType | str
    authorization_type: str
    decision: GateOutcome | str
    reason: str
    execution_time_ms: float
    entry_id: int | None = None
    event_timestamp: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    def __post_init__(self) -> None:
        try:
            event_type = GateEventType(self.event_type)
            outcome = GateOutcome(self.decision)
        except (TypeError, ValueError) as error:
            raise InvalidGateEntry(
                "event_type must be ENTRY or EXIT and decision must be "
                "GRANTED or DENIED."
            ) from error
        object.__setattr__(self, "event_type", event_type)
        object.__setattr__(self, "decision", outcome)
        if self.plate_number is None:
            if outcome is GateOutcome.GRANTED:
                raise InvalidGateEntry("A granted Gate event requires a plate_number.")
        else:
            try:
                normalized_plate = normalize_plate_number(self.plate_number)
            except InvalidPlateNumber as error:
                raise InvalidGateEntry(str(error)) from error
            object.__setattr__(self, "plate_number", normalized_plate)
        if self.zone_id is not None and type(self.zone_id) is not int:
            raise InvalidGateEntry("zone_id must be an integer or None.")
        if (
            not isinstance(self.authorization_type, str)
            or not self.authorization_type.strip()
        ):
            raise InvalidGateEntry("authorization_type must be non-empty.")
        if not isinstance(self.reason, str):
            raise InvalidGateEntry("reason must be a string.")
        if self.entry_id is not None and (
            type(self.entry_id) is not int or self.entry_id < 1
        ):
            raise InvalidGateEntry("entry_id must be a positive integer or None.")
        if isinstance(self.execution_time_ms, bool) or not isinstance(
            self.execution_time_ms, (int, float)
        ):
            raise InvalidGateEntry("execution_time_ms must be a finite number.")
        latency = float(self.execution_time_ms)
        if not math.isfinite(latency) or latency < 0:
            raise InvalidGateEntry(
                "execution_time_ms cannot be negative or non-finite."
            )
        object.__setattr__(self, "execution_time_ms", latency)
        try:
            timestamp = parse_timestamp(self.event_timestamp, "event_timestamp")
        except ValueError as error:
            raise InvalidGateEntry(str(error)) from error
        object.__setattr__(self, "event_timestamp", timestamp)

    def to_record(self) -> dict[str, object]:
        """Return keyword arguments compatible with ``gate_repo.save_gate_entry``."""
        if self.plate_number is None:
            plate_number = None
        else:
            try:
                plate_number = normalize_plate_number(self.plate_number)
            except InvalidPlateNumber as error:
                raise InvalidGateEntry(
                    "A historical Gate event with an invalid plate cannot be re-saved."
                ) from error
        return {
            "plate_number": plate_number,
            "zone_id": self.zone_id,
            "event_type": self.event_type.value,
            "authorization_type": self.authorization_type,
            "decision": self.decision.value,
            "reason": self.reason,
            "execution_time_ms": self.execution_time_ms,
            "event_timestamp": format_sqlite_timestamp(self.event_timestamp),
        }

    @classmethod
    def from_record(cls, record: Mapping[str, object]) -> "GateEntry":
        """Build a gate event from a Stage 2 gate-history dictionary."""
        try:
            raw_entry_id = record["entry_id"]
            raw_timestamp = record["event_timestamp"]
            plate_number = record["plate_number"]
            zone_id = record["zone_id"]
            event_type = record["event_type"]
            authorization_type = record["authorization_type"]
            decision = record["decision"]
            reason = record["reason"]
            execution_time_ms = record["execution_time_ms"]
        except KeyError as error:
            raise InvalidGateEntry(
                "Gate record is missing a required column."
            ) from error
        if raw_entry_id is not None and type(raw_entry_id) is not int:
            raise InvalidGateEntry("entry_id must be an integer or None.")
        if not isinstance(raw_timestamp, (str, datetime)):
            raise InvalidGateEntry("event_timestamp must be a timestamp.")
        if plate_number is not None and not isinstance(plate_number, str):
            raise InvalidGateEntry("plate_number must be a string or None.")
        if zone_id is not None and type(zone_id) is not int:
            raise InvalidGateEntry("zone_id must be an integer or None.")
        if not isinstance(event_type, (str, GateEventType)):
            raise InvalidGateEntry("event_type must be a string.")
        if not isinstance(authorization_type, str):
            raise InvalidGateEntry("authorization_type must be a string.")
        if not isinstance(decision, (str, GateOutcome)):
            raise InvalidGateEntry("decision must be a string.")
        if not isinstance(reason, str):
            raise InvalidGateEntry("reason must be a string.")
        if isinstance(execution_time_ms, bool) or not isinstance(
            execution_time_ms, (int, float)
        ):
            raise InvalidGateEntry("execution_time_ms must be a number.")
        try:
            timestamp = parse_timestamp(raw_timestamp, "event_timestamp")
            if plate_number is None:
                normalized_plate = None
            else:
                try:
                    normalized_plate = normalize_plate_number(plate_number)
                except InvalidPlateNumber:
                    # Preserve invalid historical data for read-only inspection.
                    normalized_plate = "AAA000"
            entry = cls(
                entry_id=raw_entry_id,
                plate_number=normalized_plate,
                zone_id=zone_id,
                event_type=event_type,
                authorization_type=authorization_type,
                decision=decision,
                reason=reason,
                execution_time_ms=execution_time_ms,
                event_timestamp=timestamp,
            )
            if normalized_plate == "AAA000" and plate_number is not None:
                object.__setattr__(entry, "plate_number", plate_number)
            return entry
        except ValueError as error:
            raise InvalidGateEntry(str(error)) from error
