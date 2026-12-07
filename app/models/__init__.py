"""Framework-independent domain models and integration contracts."""

from app.models.exceptions import (
    InvalidAuthorizationData,
    InvalidGateEntry,
    InvalidParkingSpaceState,
    InvalidParkingZone,
    OccupancySensorUnavailableError,
    ParkingCapacityExceeded,
)
from app.models.appeal import Appeal
from app.models.fine import Fine
from app.models.gate_decision import GateDecision
from app.models.gate_entry import (
    GateEntry,
    GateEventType,
    GateOutcome,
)
from app.models.parking_administrator import ParkingAdministrator
from app.models.parking_authorization import ParkingAuthorization
from app.models.parking_space import ParkingSpace, ParkingSpaceStatus
from app.models.plate_normalization import (
    InvalidPlateNumber,
    normalize_plate_number,
)
from app.models.parking_zone import ParkingZone
from app.models.permit import Permit
from app.models.security_officer import SecurityOfficer
from app.models.staff_member import StaffMember
from app.models.student import Student
from app.models.user import User
from app.models.vehicle import Vehicle
from app.models.visitor import Visitor
from app.models.visitor_pass import VisitorPass
from app.models.interfaces import (
    AuthorizableToken,
    AuthorizationLookup,
    GateHardwareController,
    OccupancySensorFeed,
)

__all__ = [
    "Appeal",
    "AuthorizableToken",
    "AuthorizationLookup",
    "GateDecision",
    "GateEntry",
    "GateEventType",
    "GateHardwareController",
    "GateOutcome",
    "Fine",
    "InvalidAuthorizationData",
    "InvalidGateEntry",
    "InvalidParkingSpaceState",
    "InvalidParkingZone",
    "InvalidPlateNumber",
    "OccupancySensorFeed",
    "OccupancySensorUnavailableError",
    "ParkingAdministrator",
    "ParkingAuthorization",
    "ParkingCapacityExceeded",
    "ParkingSpace",
    "ParkingSpaceStatus",
    "ParkingZone",
    "normalize_plate_number",
    "Permit",
    "SecurityOfficer",
    "StaffMember",
    "Student",
    "User",
    "Vehicle",
    "Visitor",
    "VisitorPass",
]
