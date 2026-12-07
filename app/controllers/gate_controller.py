"""Thin JSON HTTP endpoints for the Gate service."""

from typing import Any

from flask import Blueprint, Response, current_app, jsonify, request
from werkzeug.exceptions import HTTPException

from app.models import GateDecision
from app.services.gate_history_service import (
    GateHistoryPersistenceError,
    GateHistoryService,
)
from app.services.gate_service import GatePersistenceError, GateService


gate_blueprint = Blueprint("gate", __name__, url_prefix="/api/gate")


def _error_response(reason: str, status_code: int) -> tuple[Response, int]:
    return (
        jsonify(
            {
                "allowed": False,
                "reason": reason,
                "auth_type": None,
                "expires_at": None,
                "zone_id": None,
                "latency_ms": None,
            }
        ),
        status_code,
    )


def _configured_service() -> GateService | None:
    service: Any = current_app.extensions.get("gate_service")
    return service if isinstance(service, GateService) else None


def _configured_history_service() -> GateHistoryService | None:
    service: Any = current_app.extensions.get("gate_history_service")
    return service if isinstance(service, GateHistoryService) else None


def _configured_gate_service() -> GateService | None:
    service: Any = current_app.extensions.get("gate_service")
    return service if isinstance(service, GateService) else None


def _decision_response(
    service: GateService,
    decision: GateDecision,
) -> tuple[Response, int]:
    result = decision.to_dict()
    result["barrier_state"] = service.get_barrier_state()
    return jsonify(result), 200 if decision.allowed else 403


@gate_blueprint.post("/entry")
def process_entry() -> tuple[Response, int]:
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return _error_response("A JSON object is required.", 400)
    event_type = payload.get("event_type", "ENTRY")
    if not isinstance(event_type, str):
        return _error_response("event_type must be a string.", 400)

    service = _configured_service()
    if service is None:
        return _error_response("Gate service is not configured.", 503)
    try:
        decision = service.process_entry(
            plate_number=payload.get("plate_number"),
            zone_id=payload.get("zone_id"),
            qr_token=payload.get("qr_token"),
            event_type=event_type,
        )
    except GatePersistenceError:
        return _error_response("Gate decision could not be recorded.", 503)
    return _decision_response(service, decision)


@gate_blueprint.post("/exit")
def process_exit() -> tuple[Response, int]:
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return _error_response("A JSON object is required.", 400)

    service = _configured_service()
    if service is None:
        return _error_response("Gate service is not configured.", 503)
    try:
        decision = service.process_exit(
            plate_number=payload.get("plate_number"),
            zone_id=payload.get("zone_id"),
        )
    except GatePersistenceError:
        return _error_response("Gate decision could not be recorded.", 503)
    return _decision_response(service, decision)


@gate_blueprint.get("/history")
def get_history() -> tuple[Response, int]:
    raw_limit = request.args.get("limit", "50")
    try:
        limit = int(raw_limit)
    except ValueError:
        return _error_response("limit must be a positive integer.", 400)
    if limit < 1:
        return _error_response("limit must be a positive integer.", 400)

    gate_service = _configured_gate_service()
    history_service = _configured_history_service()
    if gate_service is None and history_service is None:
        return _error_response("Gate history service is unavailable.", 503)
    try:
        entries = (
            gate_service.get_recent_gate_entries(limit)
            if gate_service is not None
            else history_service.get_recent_gate_entries(limit)
        )
    except (GateHistoryPersistenceError, GatePersistenceError):
        return _error_response("Gate history is unavailable.", 503)
    return jsonify({"entries": entries}), 200


@gate_blueprint.errorhandler(Exception)
def handle_unexpected_error(error: Exception) -> tuple[Response, int] | HTTPException:
    if isinstance(error, HTTPException):
        return error
    current_app.logger.error(
        "Unhandled Gate API error (%s).",
        type(error).__name__,
    )
    return _error_response("Gate request could not be completed.", 500)


__all__ = ["gate_blueprint"]
