"""Prototype integration and database availability reporting."""

import logging
from pathlib import Path
import sqlite3

from app.models import (
    AuthorizationLookup,
    GateHardwareController,
    OccupancySensorFeed,
    OccupancySensorUnavailableError,
)
from app.repositories import gate_repo, parking_repo


_LOGGER = logging.getLogger(__name__)
_ADAPTERS = AuthorizationLookup | GateHardwareController | OccupancySensorFeed


class SystemStatusService:
    """Report configured integrations without exposing internal diagnostics."""

    def __init__(
        self,
        db_path: str | Path | None = None,
        authorization_lookup: AuthorizationLookup | None = None,
        hardware_controller: GateHardwareController | None = None,
        sensor_feed: OccupancySensorFeed | None = None,
    ) -> None:
        self._db_path = db_path
        self._authorization_lookup = authorization_lookup
        self._hardware_controller = hardware_controller
        self._sensor_feed = sensor_feed

    def get_status(self) -> dict[str, dict[str, str]]:
        return {
            "database": self._database_status(),
            "gate_hardware": self._adapter_status(
                "Gate hardware mock",
                "Gate hardware integration",
                self._hardware_controller,
            ),
            "authorization": self._adapter_status(
                "Authorization mock",
                "Authorization lookup",
                self._authorization_lookup,
            ),
            "occupancy_sensor": self._sensor_status(),
        }

    def _database_status(self) -> dict[str, str]:
        try:
            parking_repo.get_occupancy_summary(db_path=self._db_path)
            gate_repo.get_recent_gate_entries(limit=1, db_path=self._db_path)
        except sqlite3.Error as error:
            _LOGGER.warning(
                "Database status check failed (%s).",
                type(error).__name__,
            )
            return self._status(
                "SQLite database",
                "UNAVAILABLE",
                "The database schema could not be reached.",
            )
        return self._status(
            "SQLite database",
            "AVAILABLE",
            "The database schema is available.",
        )

    def _sensor_status(self) -> dict[str, str]:
        if self._sensor_feed is None:
            return self._status(
                "Occupancy sensor mock",
                "NOT_CONFIGURED",
                "No occupancy sensor feed is configured.",
            )
        try:
            self._sensor_feed.get_all_occupancy()
        except OccupancySensorUnavailableError:
            return self._status(
                "Occupancy sensor",
                "UNAVAILABLE",
                "The configured sensor feed has no current observation.",
            )
        except Exception as error:
            _LOGGER.warning(
                "Occupancy sensor status check failed (%s).",
                type(error).__name__,
            )
            return self._status(
                "Occupancy sensor",
                "UNAVAILABLE",
                "The configured sensor feed could not be checked.",
            )
        try:
            is_simulated = self._sensor_feed.is_simulated()
        except Exception as error:
            _LOGGER.warning(
                "Occupancy sensor source status failed (%s).",
                type(error).__name__,
            )
            return self._status(
                "Occupancy sensor",
                "UNAVAILABLE",
                "The configured sensor source could not be identified.",
            )
        state = "SIMULATED" if is_simulated else "AVAILABLE"
        label = (
            "Occupancy sensor mock"
            if state == "SIMULATED"
            else "Occupancy sensor"
        )
        message = (
            "Readings come from a simulated sensor."
            if state == "SIMULATED"
            else "Sensor observations are available."
        )
        return self._status(label, state, message)

    @classmethod
    def _adapter_status(
        cls,
        simulated_label: str,
        configured_label: str,
        adapter: _ADAPTERS | None,
    ) -> dict[str, str]:
        if adapter is None:
            return cls._status(
                configured_label,
                "NOT_CONFIGURED",
                "No adapter is configured.",
            )
        try:
            is_simulated = adapter.is_simulated()
        except Exception as error:
            _LOGGER.warning(
                "Integration status check failed (%s).",
                type(error).__name__,
            )
            return cls._status(
                configured_label,
                "UNAVAILABLE",
                "The configured adapter status could not be checked.",
            )
        state = "SIMULATED" if is_simulated else "AVAILABLE"
        label = simulated_label if is_simulated else configured_label
        message = (
            "This integration uses a test or simulated adapter."
            if is_simulated
            else "An adapter is configured."
        )
        return cls._status(label, state, message)

    @staticmethod
    def _status(
        label: str,
        state: str,
        message: str,
    ) -> dict[str, str]:
        return {"label": label, "state": state, "message": message}


__all__ = ["SystemStatusService"]
