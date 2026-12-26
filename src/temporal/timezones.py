"""Timezone helpers.

On Python 3.9+ the standard library ``zoneinfo`` is used. On Python 3.8 the
API-compatible ``backports.zoneinfo`` package provides the same interface.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Tuple

from .errors import RequestValidationError

try:  # pragma: no cover - exercised implicitly based on interpreter version
    from zoneinfo import ZoneInfo  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - Python 3.8 fallback
    from backports.zoneinfo import ZoneInfo  # type: ignore[no-redef]


def get_zone(name: str) -> Any:
    """Return a validated IANA timezone object or raise a validation error."""

    if not isinstance(name, str) or not name.strip():
        raise RequestValidationError(
            "INVALID_TIMEZONE", "timezone must be a non-empty string", "timezone"
        )
    try:
        return ZoneInfo(name)
    except Exception as exc:  # noqa: BLE001 - zoneinfo raises several error types
        raise RequestValidationError(
            "INVALID_TIMEZONE", "Unknown or invalid timezone: {0}".format(name), "timezone"
        ) from exc


def localize_local(
    year: int, month: int, day: int, hour: int, minute: int, tz: Any, second: int = 0
) -> Tuple[datetime, Tuple[str, ...]]:
    """Attach ``tz`` to a wall-clock time and report DST anomalies.

    Returns the aware datetime together with zero or more warning codes:
    ``DST_NONEXISTENT_LOCAL_TIME`` (shifted forward by the zoneinfo roundtrip)
    and ``DST_AMBIGUOUS_LOCAL_TIME`` (fold=0 chosen).
    """

    naive = datetime(year, month, day, hour, minute, second)
    dt0 = naive.replace(tzinfo=tz, fold=0)
    codes = []

    roundtrip = dt0.astimezone(timezone.utc).astimezone(tz)
    if (
        roundtrip.year,
        roundtrip.month,
        roundtrip.day,
        roundtrip.hour,
        roundtrip.minute,
        roundtrip.second,
    ) != (year, month, day, hour, minute, second):
        codes.append("DST_NONEXISTENT_LOCAL_TIME")
        return roundtrip, tuple(codes)

    dt1 = naive.replace(tzinfo=tz, fold=1)
    if dt1.utcoffset() != dt0.utcoffset():
        codes.append("DST_AMBIGUOUS_LOCAL_TIME")
    return dt0, tuple(codes)
