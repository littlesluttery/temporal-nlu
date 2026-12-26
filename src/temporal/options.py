"""Request options and request envelope for ``parse_text``."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, List, Optional, Tuple

from .errors import RequestValidationError
from .models import (
    CalendarMode,
    GranularityOption,
    WarningEntry,
    WeekStartDay,
)
from .timezones import get_zone

MAX_TEXT_LENGTH = 10000
DEFAULT_TIMEZONE = "Asia/Shanghai"
DEFAULT_COUNTRY = "CN"
MAX_RESULTS_LIMIT = 50


@dataclass(frozen=True)
class ParseOptions:
    """Behavioural switches for a single parse request."""

    calendar_mode: CalendarMode = CalendarMode.NONE
    include_past_candidates: bool = False
    max_results: int = 5
    granularity: GranularityOption = GranularityOption.AUTO
    week_start_day: WeekStartDay = WeekStartDay.MONDAY
    min_confidence: float = 0.5

    def validated(self) -> "ParseOptions":
        """Return a validated copy or raise ``RequestValidationError``."""

        if not isinstance(self.max_results, int) or isinstance(self.max_results, bool):
            raise RequestValidationError(
                "INVALID_OPTION", "options.max_results must be an integer", "options.max_results"
            )
        if self.max_results < 1 or self.max_results > MAX_RESULTS_LIMIT:
            raise RequestValidationError(
                "INVALID_OPTION",
                "options.max_results must be between 1 and {0}".format(MAX_RESULTS_LIMIT),
                "options.max_results",
            )
        if not isinstance(self.min_confidence, (int, float)) or isinstance(
            self.min_confidence, bool
        ):
            raise RequestValidationError(
                "INVALID_OPTION", "options.min_confidence must be numeric", "options.min_confidence"
            )
        if not 0.0 <= float(self.min_confidence) <= 1.0:
            raise RequestValidationError(
                "INVALID_OPTION",
                "options.min_confidence must be between 0 and 1",
                "options.min_confidence",
            )
        if not isinstance(self.calendar_mode, CalendarMode):
            raise RequestValidationError(
                "INVALID_OPTION", "options.calendar_mode is invalid", "options.calendar_mode"
            )
        if not isinstance(self.granularity, GranularityOption):
            raise RequestValidationError(
                "INVALID_OPTION", "options.granularity is invalid", "options.granularity"
            )
        if not isinstance(self.week_start_day, WeekStartDay):
            raise RequestValidationError(
                "INVALID_OPTION", "options.week_start_day is invalid", "options.week_start_day"
            )
        return self


@dataclass(frozen=True)
class ParseRequest:
    """Validated request envelope; ``anchor`` may be an ISO string or datetime."""

    text: str
    anchor: Optional[Any] = None
    timezone: str = DEFAULT_TIMEZONE
    language_hint: Optional[str] = None
    country: str = DEFAULT_COUNTRY
    options: ParseOptions = field(default_factory=ParseOptions)


def parse_anchor(value: Optional[Any], timezone_name: str) -> Tuple[datetime, List[WarningEntry]]:
    """Resolve the anchor into the requested timezone.

    A naive value (string or datetime) is interpreted as wall-clock time in
    ``timezone_name``. An aware value keeps its instant; if its offset differs
    from the timezone's offset at that instant a warning is returned.
    """

    tz = get_zone(timezone_name)
    warnings: List[WarningEntry] = []

    if value is None:
        return datetime.now(timezone.utc).astimezone(tz), warnings

    if isinstance(value, datetime):
        anchor = value
    elif isinstance(value, str):
        raw = value.strip()
        if not raw:
            raise RequestValidationError("INVALID_ANCHOR", "anchor must not be empty", "anchor")
        if raw.endswith(("Z", "z")):
            raw = raw[:-1] + "+00:00"
        try:
            anchor = datetime.fromisoformat(raw)
        except ValueError as exc:
            raise RequestValidationError(
                "INVALID_ANCHOR", "anchor is not a valid ISO 8601 datetime", "anchor"
            ) from exc
    else:
        raise RequestValidationError(
            "INVALID_ANCHOR", "anchor must be an ISO 8601 string or datetime", "anchor"
        )

    if anchor.tzinfo is None:
        return anchor.replace(tzinfo=tz), warnings

    converted = anchor.astimezone(tz)
    if anchor.utcoffset() != converted.utcoffset():
        warnings.append(
            WarningEntry(
                code="ANCHOR_TIMEZONE_MISMATCH",
                message="anchor offset does not match the requested timezone at that instant",
            )
        )
    return converted, warnings
