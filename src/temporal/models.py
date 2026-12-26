"""Core domain models shared by rules, resolver, calendar and serializer."""

from __future__ import annotations

import enum
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Dict, Optional, Tuple


class Granularity(str, enum.Enum):
    DAY = "day"
    HOUR = "hour"
    MINUTE = "minute"
    SECOND = "second"


class ResultType(str, enum.Enum):
    POINT = "point"
    RANGE = "range"
    SET = "set"


class CalendarMode(str, enum.Enum):
    NONE = "none"
    WORKDAY_ONLY = "workday_only"
    HOLIDAY_ONLY = "holiday_only"
    EXCLUDE_HOLIDAYS = "exclude_holidays"


class WeekStartDay(str, enum.Enum):
    MONDAY = "monday"
    SUNDAY = "sunday"


class GranularityOption(str, enum.Enum):
    AUTO = "auto"
    DAY = "day"
    DATETIME = "datetime"


@dataclass(frozen=True)
class WarningEntry:
    """Structured warning emitted alongside results."""

    code: str
    message: str
    matched_text: Optional[str] = None
    result_index: Optional[int] = None

    def to_dict(self) -> Dict[str, Any]:
        data: Dict[str, Any] = {"code": self.code, "message": self.message}
        if self.matched_text is not None:
            data["matched_text"] = self.matched_text
        if self.result_index is not None:
            data["result_index"] = self.result_index
        return data


@dataclass(frozen=True)
class CalendarApplied:
    """Describes how the calendar layer transformed a result."""

    mode: CalendarMode
    country: str
    excluded_dates: Tuple[date, ...]
    note: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "mode": self.mode.value,
            "country": self.country,
            "excluded_dates": [d.isoformat() for d in self.excluded_dates],
            "note": self.note,
        }


@dataclass(frozen=True)
class DateSegment:
    """Inclusive date segment used for ``type=set`` results and holiday ranges."""

    start: date
    end: date

    def __post_init__(self) -> None:
        if self.end < self.start:
            raise ValueError("DateSegment.end must not be earlier than start")


@dataclass(frozen=True)
class Interval:
    """Half-open interval ``[start, end)`` in absolute (aware) time."""

    start: datetime
    end: Optional[datetime]
    granularity: Granularity

    def __post_init__(self) -> None:
        if self.start.tzinfo is None:
            raise ValueError("Interval.start must be timezone-aware")
        if self.end is not None:
            if self.end.tzinfo is None:
                raise ValueError("Interval.end must be timezone-aware")
            if self.end < self.start:
                raise ValueError("Interval.end must not be earlier than start")


@dataclass(frozen=True)
class ParsedItem:
    """One serialized-result-ready parse result."""

    matched_text: str
    type: ResultType
    start: datetime
    end: Optional[datetime]
    granularity: Granularity
    confidence: float
    source: str
    calendar_applied: Optional[CalendarApplied] = None
    segments: Tuple[DateSegment, ...] = ()


@dataclass(frozen=True)
class ParseResponse:
    """Top-level response model returned by ``parse_text``."""

    request_id: str
    anchor_used: datetime
    timezone: str
    results: Tuple[ParsedItem, ...]
    warnings: Tuple[WarningEntry, ...] = ()

    def to_dict(self) -> Dict[str, Any]:
        from .serialization import serialize_response

        return serialize_response(self)
