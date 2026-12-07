"""HTTP routes for the occupancy dashboard and its JSON API."""

from typing import Any

from flask import Blueprint, Response, current_app, jsonify, render_template

from app.services.occupancy_service import (
    OccupancyDataInconsistencyError,
    OccupancyPersistenceError,
    OccupancyService,
    ZoneNotFoundError,
)
from app.services.gate_history_service import (
    GateHistoryPersistenceError,
    GateHistoryService,
)
from app.services.gate_service import GatePersistenceError, GateService


main_blueprint = Blueprint("main", __name__)


def _configured_service() -> OccupancyService | None:
    service: Any = current_app.extensions.get("occupancy_service")
    return service if isinstance(service, OccupancyService) else None


def _configured_history_service() -> GateHistoryService | None:
    service: Any = current_app.extensions.get("gate_history_service")
    return service if isinstance(service, GateHistoryService) else None


def _configured_gate_service() -> GateService | None:
    service: Any = current_app.extensions.get("gate_service")
    return service if isinstance(service, GateService) else None


def _occupancy_error(
    reason: str,
    status_code: int,
    issues: list[dict[str, object]] | None = None,
) -> tuple[Response, int]:
    result: dict[str, object] = {"error": reason}
    if issues is not None:
        result["issues"] = issues
    return jsonify(result), status_code


@main_blueprint.get("/")
@main_blueprint.get("/dashboard")
def dashboard() -> tuple[str, int] | str:
    service = _configured_service()
    if service is None:
        return (
            render_template(
                "dashboard.html",
                dashboard_data=None,
                initial_error="Occupancy service is not configured.",
                active_page="dashboard",
            ),
            503,
        )
    try:
        dashboard_data = service.get_dashboard_data()
    except OccupancyDataInconsistencyError as error:
        current_app.logger.error("Occupancy consistency validation failed.")
        return (
            render_template(
                "dashboard.html",
                dashboard_data=None,
                initial_error="Occupancy data is inconsistent.",
                initial_issues=error.issues,
                active_page="dashboard",
            ),
            409,
        )
    except OccupancyPersistenceError as error:
        current_app.logger.error(
            "Dashboard persistence request failed (%s).",
            type(error.__cause__).__name__ if error.__cause__ else type(error).__name__,
        )
        return (
            render_template(
                "dashboard.html",
                dashboard_data=None,
                initial_error="Occupancy information is temporarily unavailable.",
                active_page="dashboard",
            ),
            503,
        )
    return render_template(
        "dashboard.html",
        dashboard_data=dashboard_data,
        initial_error=None,
        active_page="dashboard",
    )


@main_blueprint.get("/occupancy")
def occupancy_page() -> tuple[str, int] | str:
    service = _configured_service()
    if service is None:
        return (
            render_template(
                "occupancy.html",
                dashboard_data=None,
                initial_error="Occupancy service is not configured.",
                active_page="occupancy",
            ),
            503,
        )
    try:
        dashboard_data = service.get_dashboard_data()
    except OccupancyDataInconsistencyError as error:
        current_app.logger.error("Occupancy consistency validation failed.")
        return (
            render_template(
                "occupancy.html",
                dashboard_data=None,
                initial_error="Occupancy data is inconsistent.",
                initial_issues=error.issues,
                active_page="occupancy",
            ),
            409,
        )
    except OccupancyPersistenceError as error:
        current_app.logger.error(
            "Occupancy page persistence request failed (%s).",
            type(error.__cause__).__name__ if error.__cause__ else type(error).__name__,
        )
        return (
            render_template(
                "occupancy.html",
                dashboard_data=None,
                initial_error="Occupancy information is temporarily unavailable.",
                active_page="occupancy",
            ),
            503,
        )
    return render_template(
        "occupancy.html",
        dashboard_data=dashboard_data,
        initial_error=None,
        active_page="occupancy",
    )


@main_blueprint.get("/gate")
def gate_simulator() -> tuple[str, int] | str:
    service = _configured_service()
    if service is None:
        return (
            render_template(
                "gate_simulator.html",
                zones=[],
                gate_available=_configured_gate_service() is not None,
                initial_error="Occupancy service is not configured.",
                active_page="gate",
            ),
            503,
        )
    try:
        zones = service.get_all_zones_occupancy()
    except OccupancyDataInconsistencyError as error:
        current_app.logger.error("Gate simulator zone data is inconsistent.")
        return (
            render_template(
                "gate_simulator.html",
                zones=[],
                gate_available=_configured_gate_service() is not None,
                initial_error="Parking zone data is inconsistent.",
                initial_issues=error.issues,
                active_page="gate",
            ),
            409,
        )
    except OccupancyPersistenceError as error:
        current_app.logger.error(
            "Gate simulator zone request failed (%s).",
            type(error.__cause__).__name__ if error.__cause__ else type(error).__name__,
        )
        return (
            render_template(
                "gate_simulator.html",
                zones=[],
                gate_available=_configured_gate_service() is not None,
                initial_error="Parking zones are temporarily unavailable.",
                active_page="gate",
            ),
            503,
        )
    return render_template(
        "gate_simulator.html",
        zones=zones,
        gate_available=_configured_gate_service() is not None,
        initial_error=None,
        active_page="gate",
    )


@main_blueprint.get("/gate/history")
def gate_history_page() -> tuple[str, int] | str:
    gate_service = _configured_gate_service()
    history_service = _configured_history_service()
    if gate_service is None and history_service is None:
        return (
            render_template(
                "gate_history.html",
                entries=[],
                initial_error="Gate history service is unavailable.",
                active_page="history",
            ),
            503,
        )
    try:
        entries = (
            gate_service.get_recent_gate_entries()
            if gate_service is not None
            else history_service.get_recent_gate_entries()
        )
    except (GateHistoryPersistenceError, GatePersistenceError) as error:
        current_app.logger.error(
            "Gate history page request failed (%s).",
            type(error.__cause__).__name__ if error.__cause__ else type(error).__name__,
        )
        return (
            render_template(
                "gate_history.html",
                entries=[],
                initial_error="Gate history is temporarily unavailable.",
                active_page="history",
            ),
            503,
        )
    return render_template(
        "gate_history.html",
        entries=entries,
        initial_error=None,
        active_page="history",
    )


@main_blueprint.get("/api/occupancy")
def get_all_occupancy() -> tuple[Response, int]:
    service = _configured_service()
    if service is None:
        return _occupancy_error("Occupancy service is unavailable.", 503)
    try:
        return jsonify(service.get_dashboard_data()), 200
    except OccupancyDataInconsistencyError as error:
        return _occupancy_error(
            "Persisted occupancy data is inconsistent.",
            409,
            error.issues,
        )
    except OccupancyPersistenceError as error:
        current_app.logger.error(
            "Occupancy API persistence request failed (%s).",
            type(error.__cause__).__name__ if error.__cause__ else type(error).__name__,
        )
        return _occupancy_error("Occupancy information is unavailable.", 503)


@main_blueprint.get("/api/occupancy/zones/<int:zone_id>")
def get_zone_occupancy(zone_id: int) -> tuple[Response, int]:
    service = _configured_service()
    if service is None:
        return _occupancy_error("Occupancy service is unavailable.", 503)
    try:
        return jsonify(service.get_zone_occupancy(zone_id)), 200
    except ZoneNotFoundError:
        return _occupancy_error("Parking zone was not found.", 404)
    except OccupancyDataInconsistencyError as error:
        return _occupancy_error(
            "Persisted occupancy data is inconsistent.",
            409,
            error.issues,
        )
    except OccupancyPersistenceError as error:
        current_app.logger.error(
            "Zone occupancy persistence request failed (%s).",
            type(error.__cause__).__name__ if error.__cause__ else type(error).__name__,
        )
        return _occupancy_error("Occupancy information is unavailable.", 503)


__all__ = ["main_blueprint"]
