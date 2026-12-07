"""Canonical plate normalization and validation for Core/Gate boundaries."""

import re


class InvalidPlateNumber(ValueError):
    """Raised when a value is not a valid SCPPMS plate."""


_PLATE_PATTERN = re.compile(r"[A-Z]{3}[0-9]{3}")


def normalize_plate_number(value: object) -> str:
    """Normalize a plate under D12 and enforce the approved ``ABC123`` format.

    Whitespace is removed and ASCII English letters are uppercased. Other
    characters are rejected rather than transliterated or converted.
    """
    if not isinstance(value, str):
        raise InvalidPlateNumber("plate_number must be a string.")
    compact = "".join(value.split())
    if not compact:
        raise InvalidPlateNumber("plate_number cannot be empty.")
    if not compact.isascii() or not compact.isalnum():
        raise InvalidPlateNumber(
            "plate_number must contain three English letters followed by three ASCII digits."
        )
    normalized = compact.upper()
    if _PLATE_PATTERN.fullmatch(normalized) is None:
        raise InvalidPlateNumber(
            "plate_number must contain exactly three English letters followed by three ASCII digits."
        )
    return normalized


__all__ = ["InvalidPlateNumber", "normalize_plate_number"]
