"""Flask application package and application factory."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from config import Config, DevelopmentConfig

if TYPE_CHECKING:
    from flask import Flask, Response


def create_app(config_class: type[Config] = DevelopmentConfig) -> Flask:
    import sqlite3

    from flask import Flask, jsonify, render_template, request
    from werkzeug.exceptions import HTTPException

    from app.db import initialize_database
    from app.controllers.gate_controller import gate_blueprint
    from app.controllers.main_controller import main_blueprint
    from app.models.interfaces import (
        AuthorizationLookup,
        GateHardwareController,
        OccupancySensorFeed,
    )
    from app.services.gate_history_service import GateHistoryService
    from app.services.gate_service import GateService
    from app.services.occupancy_service import OccupancyService
    from app.services.system_status_service import SystemStatusService

    app = Flask(
        __name__,
        template_folder="templates",
        static_folder="static",
    )
    app.config.from_object(config_class)
    database_path = app.config.get("DATABASE_PATH")
    if not isinstance(database_path, (str, Path)) or not str(database_path).strip():
        raise RuntimeError("DATABASE_PATH must be a non-empty filesystem path.")
    database_path = str(database_path)
    app.register_blueprint(gate_blueprint)
    app.register_blueprint(main_blueprint)

    sensor_feed = app.config.get("OCCUPANCY_SENSOR_FEED")
    if sensor_feed is not None and not isinstance(sensor_feed, OccupancySensorFeed):
        raise TypeError("OCCUPANCY_SENSOR_FEED must implement OccupancySensorFeed.")

    authorization_lookup = app.config.get("GATE_AUTHORIZATION_LOOKUP")
    hardware_controller = app.config.get("GATE_HARDWARE_CONTROLLER")
    if (
        authorization_lookup is None
        and hardware_controller is None
        and app.config.get("ENABLE_SIMULATED_GATE_ADAPTERS", False)
    ):
        from app.adapters.mocks import (
            MockAuthorizationLookup,
            MockGateHardwareController,
        )

        authorization_lookup = MockAuthorizationLookup()
        hardware_controller = MockGateHardwareController()
    if (authorization_lookup is None) != (hardware_controller is None):
        raise RuntimeError(
            "Both GATE_AUTHORIZATION_LOOKUP and GATE_HARDWARE_CONTROLLER "
            "must be configured together."
        )
    if authorization_lookup is not None and hardware_controller is not None:
        if not isinstance(authorization_lookup, AuthorizationLookup):
            raise TypeError(
                "GATE_AUTHORIZATION_LOOKUP must implement AuthorizationLookup."
            )
        if not isinstance(hardware_controller, GateHardwareController):
            raise TypeError(
                "GATE_HARDWARE_CONTROLLER must implement GateHardwareController."
            )
    try:
        initialize_database(database_path)
    except (OSError, sqlite3.Error) as error:
        raise RuntimeError(
            "Could not initialize the configured SQLite database. "
            "Check DATABASE_PATH permissions and run `python -m app.db` "
            "with the same DATABASE_PATH."
        ) from error

    app.extensions["occupancy_service"] = OccupancyService(
        db_path=app.config["DATABASE_PATH"],
        sensor_feed=sensor_feed,
    )
    app.extensions["gate_history_service"] = GateHistoryService(
        db_path=app.config["DATABASE_PATH"],
    )
    if authorization_lookup is not None and hardware_controller is not None:
        app.extensions["gate_service"] = GateService(
            authorization_lookup=authorization_lookup,
            hardware_controller=hardware_controller,
            db_path=app.config["DATABASE_PATH"],
        )

    app.extensions["system_status_service"] = SystemStatusService(
        db_path=app.config["DATABASE_PATH"],
        authorization_lookup=authorization_lookup,
        hardware_controller=hardware_controller,
        sensor_feed=sensor_feed,
    )

    @app.context_processor
    def inject_system_status() -> dict[str, object]:
        return {
            "system_status": app.extensions[
                "system_status_service"
            ].get_status()
        }

    @app.get("/health")
    def health_check() -> Response:
        return jsonify({"status": "ok"})

    @app.errorhandler(Exception)
    def handle_unexpected_error(
        error: Exception,
    ) -> tuple[Response | str, int] | HTTPException:
        if isinstance(error, HTTPException):
            return error
        app.logger.error(
            "Unhandled application error (%s).",
            type(error).__name__,
        )
        if request.path.startswith("/api/"):
            return jsonify({"error": "The request could not be completed."}), 500
        return (
            render_template(
                "error.html",
                active_page="",
            ),
            500,
        )

    return app
