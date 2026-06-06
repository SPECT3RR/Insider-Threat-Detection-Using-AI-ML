from datetime import datetime, timezone
from typing import Optional


def utc_isoformat(value: Optional[datetime] = None) -> str:
    """Serialize a UTC datetime with an explicit timezone for browser clients."""
    timestamp = value or datetime.now(timezone.utc)
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)
    else:
        timestamp = timestamp.astimezone(timezone.utc)
    return timestamp.isoformat().replace("+00:00", "Z")
