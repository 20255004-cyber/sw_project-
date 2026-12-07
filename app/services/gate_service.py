"""Gate entry/exit decisions, authorization, and transaction coordination."""

from datetime import datetime, timezone
import logging
from pathlib import Path
import sqlite3
from time import perf_counter

from app.models import (
    AuthorizableToken,
    AuthorizationLookup,
    GateDecision,
    GateEntry,
    GateEventType,
    GateHardwareController,
    GateOutcome,
    InvalidAuthorizationData,
    ParkingCapacityExceeded,
    ParkingSpace,
    ParkingZone,
    InvalidPlateNumber,
    normalize_plate_number,
)
from app.repositories import gate_repo
from app.services.gate_history_service import (
    GateHistoryPersistenceError,
    GateHistoryService,
)


_LOGGER = logging.getLogger(__name__)


class GatePersistenceError(RuntimeError):
    """Raised when a gate decision cannot be safely persisted."""


class GateService:
    """Apply gate access rules using injected contracts and SQLite repositories."""

    def __init__(
        self,
        authorization_lookup: AuthorizationLookup,
        hardware_controller: GateHardwareController,
        db_path: str | Path | None = None,
    ) -> None:
        self._authorization_lookup = authorization_lookup
        self._hardware_controller = hardware_controller
        self._db_path = db_path
        self._history_service = GateHistoryService(db_path)

    def process_entry(
        self,
        plate_number: str | None,
        zone_id: int | None,
        qr_token: str | None = None,
        event_type: str = GateEventType.ENTRY.value,
    ) -> GateDecision:
        started_at = perf_counter()
        persisted_zone_id = self._valid_zone_id(zone_id)
        input_plate = self._clean_plate(plate_number)

        if event_type != GateEventType.ENTRY.value:
            return self._record_denial(
                started_at,
                "Only ENTRY events are accepted by the entry operation.",
                input_plate,
                persisted_zone_id,
                GateEventType.ENTRY,
            )
        if persisted_zone_id is None:
            return self._record_denial(
                started_at,
                "A valid zone_id is required.",
                input_plate,
                None,
                GateEventType.ENTRY,
            )
        if plate_number is not None and not isinstance(plate_number, str):
            return self._record_denial(
                started_at,
                "plate_number must be a string.",
                None,
                persisted_zone_id,
                GateEventType.ENTRY,
            )
        if plate_number is not None and input_plate is None:
            reason = (
                "INVALID_PLATE_FORMAT: plate_number is empty."
                if isinstance(plate_number, str) and not plate_number.strip()
                else "INVALID_PLATE_FORMAT: expected three English letters followed by three ASCII digits."
            )
            return self._record_denial(
                started_at,
                reason,
                None,
                persisted_zone_id,
                GateEventType.ENTRY,
            )
        if qr_token is not None and not isinstance(qr_token, str):
            return self._record_denial(
                started_at,
                "qr_token must be a string.",
                input_plate,
                persisted_zone_id,
                GateEventType.ENTRY,
            )
        if (plate_number is None) == (qr_token is None):
            return self._record_denial(
                started_at,
                "Provide exactly one of plate_number or qr_token.",
                input_plate,
                persisted_zone_id,
                GateEventType.ENTRY,
            )
        if input_plate is None and qr_token == "":
            return self._record_denial(
                started_at,
                "qr_token cannot be empty.",
                None,
                persisted_zone_id,
                GateEventType.ENTRY,
            )

        try:
            token = self._authorization_lookup.find_authorization(
                input_plate,
                qr_token,
                persisted_zone_id,
            )
        except InvalidAuthorizationData:
            return self._record_denial(
                started_at,
                "Authorization request is invalid.",
                input_plate,
                persisted_zone_id,
                GateEventType.ENTRY,
            )
        except Exception as error:
            _LOGGER.error(
                "Authorization lookup failed (%s).",
                type(error).__name__,
            )
            return self._record_denial(
                started_at,
                "Authorization lookup is unavailable.",
                input_plate,
                persisted_zone_id,
                GateEventType.ENTRY,
            )
        if token is None:
            return self._record_denial(
                started_at,
                "No matching authorization was found.",
                input_plate,
                persisted_zone_id,
                GateEventType.ENTRY,
            )
        if not isinstance(token, AuthorizableToken):
            return self._record_denial(
                started_at,
                "Authorization lookup returned an invalid result.",
                input_plate,
                persisted_zone_id,
                GateEventType.ENTRY,
            )

        try:
            token_plate = self._clean_plate(token.plate_number)
            valid = token.is_valid()
            authorized_zone_id = token.get_authorized_zone()
            authorized_roles = token.get_authorized_roles()
            expires_at = token.get_expiration()
            auth_type = token.get_authorization_type()
        except Exception as error:
            _LOGGER.error(
                "Authorization data could not be read (%s).",
                type(error).__name__,
            )
            return self._record_denial(
                started_at,
                "Authorization data is unavailable.",
                input_plate,
                persisted_zone_id,
                GateEventType.ENTRY,
            )

        plate_to_log = token_plate or input_plate
        if token_plate is None:
            return self._record_denial(
                started_at,
                "Authorization does not identify a vehicle.",
                plate_to_log,
                persisted_zone_id,
                GateEventType.ENTRY,
                auth_type=self._clean_auth_type(auth_type),
                expires_at=expires_at if isinstance(expires_at, datetime) else None,
            )
        if input_plate is not None and input_plate != token_plate:
            return self._record_denial(
                started_at,
                "Authorization does not match the requested plate.",
                token_plate,
                persisted_zone_id,
                GateEventType.ENTRY,
                auth_type=self._clean_auth_type(auth_type),
            )
        if type(valid) is not bool or not valid:
            return self._record_denial(
                started_at,
                "Authorization is not valid or approved.",
                token_plate,
                persisted_zone_id,
                GateEventType.ENTRY,
                auth_type=self._clean_auth_type(auth_type),
            )
        if expires_at is not None and not isinstance(expires_at, datetime):
            return self._record_denial(
                started_at,
                "Authorization expiration data is invalid.",
                token_plate,
                persisted_zone_id,
                GateEventType.ENTRY,
                auth_type=self._clean_auth_type(auth_type),
            )
        if expires_at is not None and self._as_utc(expires_at) <= datetime.now(
            timezone.utc
        ):
            return self._record_denial(
                started_at,
                "Authorization has expired.",
                token_plate,
                persisted_zone_id,
                GateEventType.ENTRY,
                auth_type=self._clean_auth_type(auth_type),
                expires_at=expires_at,
            )
        if (
            type(authorized_zone_id) is not int
            or authorized_zone_id != persisted_zone_id
        ):
            return self._record_denial(
                started_at,
                "Authorization is not valid for the requested zone.",
                token_plate,
                persisted_zone_id,
                GateEventType.ENTRY,
                auth_type=self._clean_auth_type(auth_type),
                expires_at=expires_at,
            )
        if not isinstance(authorized_roles, frozenset) or any(
            not isinstance(role, str) or not role.strip()
            for role in authorized_roles
        ):
            return self._record_denial(
                started_at,
                "Authorization role data is invalid.",
                token_plate,
                persisted_zone_id,
                GateEventType.ENTRY,
                auth_type=self._clean_auth_type(auth_type),
                expires_at=expires_at,
            )

        normalized_roles = frozenset(role.strip() for role in authorized_roles)
        normalized_auth_type = self._clean_auth_type(auth_type)
        barrier_opened = False
        allowed = False
        reason = "Entry was denied."

        try:
            with gate_repo.gate_operation(self._db_path) as transaction:
                zone_record = transaction.parking.get_zone_with_occupancy(
                    persisted_zone_id
                )
                if zone_record is None:
                    reason = "The requested parking zone does not exist."
                    persisted_zone_id = None
                else:
                    occupied_spaces = zone_record["occupied_spaces"]
                    if type(occupied_spaces) is not int:
                        raise sqlite3.DatabaseError(
                            "Zone occupancy query returned invalid data."
                        )
                    try:
                        zone = ParkingZone.from_record(
                            zone_record,
                            occupied_spaces=occupied_spaces,
                        )
                    except (ParkingCapacityExceeded, ValueError):
                        reason = "Parking zone configuration is invalid."
                    else:
                        parked_space = transaction.parking.find_occupied_space(
                            token_plate
                        )
                        if not zone.is_active:
                            reason = "The requested parking zone is inactive."
                        elif not any(
                            zone.is_role_allowed(role) for role in normalized_roles
                        ):
                            reason = "Authorization role is not allowed in this zone."
                        elif parked_space is not None:
                            reason = "Vehicle is already parked."
                        elif not zone.has_available_capacity():
                            reason = "Parking zone capacity is full."
                        else:
                            available_record = (
                                transaction.parking.find_available_space(
                                    persisted_zone_id
                                )
                            )
                            if available_record is None:
                                reason = "No available parking space was found."
                            else:
                                space = ParkingSpace.from_record(available_record)
                                expected_status = space.status
                                space.occupy(token_plate)
                                if self._open_barrier():
                                    barrier_opened = True
                                else:
                                    reason = (
                                        "Barrier operation failed."
                                        if self._close_barrier()
                                        else "Barrier operation failed; "
                                        "barrier closure could not be confirmed."
                                    )
                                if barrier_opened:
                                    try:
                                        occupied = (
                                            transaction.parking.save_space_transition(
                                                space,
                                                expected_status,
                                            )
                                        )
                                    except sqlite3.IntegrityError:
                                        occupied = False
                                        reason = (
                                            "Vehicle occupancy could not be recorded."
                                        )
                                    if occupied:
                                        allowed = True
                                        reason = "Access granted."
                                    else:
                                        barrier_opened = False
                                        reason = self._compensation_reason(
                                            "Parking space could not be occupied."
                                        )

                self._save_decision(
                    transaction,
                    started_at,
                    plate_to_log,
                    persisted_zone_id,
                    GateEventType.ENTRY,
                    allowed,
                    reason,
                    normalized_auth_type or "UNKNOWN",
                )
        except sqlite3.Error as error:
            if barrier_opened:
                barrier_closed = self._close_barrier()
                reason = (
                    "Database operation failed; the barrier was closed."
                    if barrier_closed
                    else "Database operation failed; barrier closure "
                    "could not be confirmed."
                )
                return self._record_denial(
                    started_at,
                    reason,
                    plate_to_log,
                    persisted_zone_id,
                    GateEventType.ENTRY,
                    auth_type=normalized_auth_type,
                    expires_at=expires_at,
                )
            raise GatePersistenceError(
                "Gate decision could not be persisted."
            ) from error

        return GateDecision(
            allowed=allowed,
            reason=reason,
            auth_type=normalized_auth_type,
            expires_at=expires_at,
            zone_id=persisted_zone_id,
            latency_ms=self._elapsed_ms(started_at),
        )

    def process_exit(
        self,
        plate_number: str | None,
        zone_id: int | None,
    ) -> GateDecision:
        """Report that exit validation is deferred by approved decision D9."""
        del plate_number, zone_id
        started_at = perf_counter()
        return GateDecision(
            allowed=False,
            reason="EXIT_WORKFLOW_DEFERRED_BY_D9",
            auth_type=None,
            zone_id=None,
            latency_ms=self._elapsed_ms(started_at),
        )

    def get_recent_gate_entries(
        self,
        limit: int = 50,
    ) -> list[dict[str, object]]:
        try:
            return self._history_service.get_recent_gate_entries(limit)
        except GateHistoryPersistenceError as error:
            raise GatePersistenceError(
                "Gate history could not be retrieved."
            ) from error

    def get_barrier_state(self) -> str:
        """Return a safe barrier state label for simulator responses."""
        try:
            is_open = self._hardware_controller.get_barrier_status()
        except Exception as error:
            _LOGGER.error(
                "Barrier status could not be read (%s).",
                type(error).__name__,
            )
            return "UNAVAILABLE"
        if type(is_open) is not bool:
            _LOGGER.error("Barrier status adapter returned an invalid state.")
            return "UNKNOWN"
        return "OPEN" if is_open else "CLOSED"

    def _record_denial(
        self,
        started_at: float,
        reason: str,
        plate_number: str | None,
        zone_id: int | None,
        event_type: GateEventType,
        auth_type: str | None = None,
        expires_at: datetime | None = None,
    ) -> GateDecision:
        try:
            with gate_repo.gate_operation(self._db_path) as transaction:
                persisted_zone_id = transaction.parking.resolve_zone_id(zone_id)
                self._save_decision(
                    transaction,
                    started_at,
                    plate_number,
                    persisted_zone_id,
                    event_type,
                    False,
                    reason,
                    auth_type or "UNKNOWN",
                )
        except sqlite3.Error as error:
            raise GatePersistenceError(
                "Denied gate decision could not be recorded."
            ) from error
        return GateDecision(
            allowed=False,
            reason=reason,
            auth_type=auth_type,
            expires_at=expires_at,
            zone_id=persisted_zone_id,
            latency_ms=self._elapsed_ms(started_at),
        )

    @staticmethod
    def _save_decision(
        transaction: gate_repo.GateOperationTransaction,
        started_at: float,
        plate_number: str | None,
        zone_id: int | None,
        event_type: GateEventType,
        allowed: bool,
        reason: str,
        authorization_type: str,
    ) -> None:
        entry = GateEntry(
            plate_number=plate_number,
            zone_id=zone_id,
            event_type=event_type,
            authorization_type=authorization_type,
            decision=GateOutcome.GRANTED if allowed else GateOutcome.DENIED,
            reason=reason,
            execution_time_ms=0,
        )
        entry_id = transaction.save_gate_entry(entry)
        transaction.update_execution_time(
            entry_id,
            GateService._elapsed_ms(started_at),
        )

    def _compensation_reason(self, reason: str) -> str:
        if self._close_barrier():
            return reason
        return f"{reason} Barrier closure could not be confirmed."

    def _open_barrier(self) -> bool:
        try:
            self._hardware_controller.open_barrier()
            if self._hardware_controller.get_barrier_status() is not True:
                raise RuntimeError("Barrier did not report an open state.")
        except Exception as error:
            _LOGGER.error(
                "Barrier open failed (%s).",
                type(error).__name__,
            )
            return False
        return True

    def _close_barrier(self) -> bool:
        try:
            self._hardware_controller.close_barrier()
            if self._hardware_controller.get_barrier_status() is not False:
                raise RuntimeError("Barrier did not report a closed state.")
        except Exception as error:
            _LOGGER.error(
                "Barrier compensation failed (%s).",
                type(error).__name__,
            )
            return False
        return True

    @staticmethod
    def _clean_plate(plate_number: object) -> str | None:
        if plate_number is None:
            return None
        try:
            return normalize_plate_number(plate_number)
        except InvalidPlateNumber:
            return None

    @staticmethod
    def _clean_auth_type(auth_type: object) -> str | None:
        if not isinstance(auth_type, str) or not auth_type.strip():
            return None
        return auth_type.strip()

    @staticmethod
    def _valid_zone_id(zone_id: object) -> int | None:
        if type(zone_id) is not int or zone_id < 1:
            return None
        return zone_id

    @staticmethod
    def _as_utc(value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    @staticmethod
    def _elapsed_ms(started_at: float) -> float:
        return (perf_counter() - started_at) * 1000

