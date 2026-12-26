"""Convert internal parse models into API JSON dictionaries.

Every time value is rendered as a local-time string without offset, e.g.
``2026-12-23 08:10:30``. Whole-day results use inclusive bounds: the start is
``00:00:00`` and the end is ``23:59:59`` of the last covered day.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Dict

from .models import Granularity, ParsedItem, ParseResponse, ResultType
from .timezones import localize_local


def _format_local(value: Any, tz: Any) -> str:
    local = value.astimezone(tz)
    return "{0:04d}-{1:02d}-{2:02d} {3:02d}:{4:02d}:{5:02d}".format(
        local.year, local.month, local.day, local.hour, local.minute, local.second
    )


def _day_boundary(day: date, hour: int, minute: int, second: int, tz: Any) -> str:
    resolved, _codes = localize_local(day.year, day.month, day.day, hour, minute, tz, second)
    return _format_local(resolved, tz)


def _day_start(day: date, tz: Any) -> str:
    return _day_boundary(day, 0, 0, 0, tz)


def _day_end(day: date, tz: Any) -> str:
    return _day_boundary(day, 23, 59, 59, tz)


def _last_included_day(end: Any) -> date:
    return (end - timedelta(microseconds=1)).date()


def serialize_item(item: ParsedItem, tz: Any) -> Dict[str, Any]:
    start_text = _format_local(item.start, tz)
    data: Dict[str, Any] = {
        "matched_text": item.matched_text,
        "type": item.type.value,
        "start": start_text,
    }

    if item.end is None:
        data["end"] = None
    elif item.type == ResultType.POINT:
        data["end"] = start_text
    elif item.type == ResultType.SET:
        data["end"] = _day_end(_last_included_day(item.end), tz)
    elif item.granularity == Granularity.DAY:
        data["end"] = _day_end(_last_included_day(item.end), tz)
    else:
        data["end"] = _format_local(item.end, tz)

    data["granularity"] = item.granularity.value
    data["confidence"] = round(item.confidence, 2)
    data["source"] = item.source

    if item.calendar_applied is not None:
        data["calendar_applied"] = item.calendar_applied.to_dict()
    if item.type == ResultType.SET:
        data["segments"] = [
            {
                "start": _day_start(segment.start, tz),
                "end": _day_end(segment.end, tz),
            }
            for segment in item.segments
        ]
    return data


def serialize_response(response: ParseResponse) -> Dict[str, Any]:
    tz = response.anchor_used.tzinfo
    return {
        "request_id": response.request_id,
        "anchor_used": _format_local(response.anchor_used, tz),
        "timezone": response.timezone,
        "results": [serialize_item(item, tz) for item in response.results],
        "warnings": [warning.to_dict() for warning in response.warnings],
    }
