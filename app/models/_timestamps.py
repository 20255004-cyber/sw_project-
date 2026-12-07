"""Timestamp conversion shared by database-compatible domain models."""

from datetime import datetime, timezone


def parse_timestamp(value: datetime | str, field_name: str) -> datetime:
    if isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as error:
            raise ValueError(f"{field_name} must be a valid ISO timestamp.") from error
    elif isinstance(value, datetime):
        parsed = value
    else:
        raise ValueError(f"{field_name} must be a datetime or ISO timestamp.")

    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def format_sqlite_timestamp(value: datetime) -> str:
    normalized = parse_timestamp(value, "timestamp").replace(tzinfo=None)
    return normalized.isoformat(sep=" ", timespec="microseconds")
