"""Shared helpers for tests."""

from __future__ import annotations

from typing import Any, Dict, List

from temporal import ParseOptions, ParseRequest, parse_text

DEFAULT_ANCHOR = "2026-12-23T10:30:00+08:00"


def day_start(day: str) -> str:
    """Serialize the inclusive start of a local day."""

    return "{0} 00:00:00".format(day)


def day_end(day: str) -> str:
    """Serialize the inclusive end of a local day."""

    return "{0} 23:59:59".format(day)


def day_range(start: str, end_inclusive: str):
    """Return the inclusive local day boundaries for a whole-day result."""

    return day_start(start), day_end(end_inclusive)


def parse(
    text: str,
    anchor: Any = DEFAULT_ANCHOR,
    timezone: str = "Asia/Shanghai",
    language_hint: Any = None,
    country: str = "CN",
    **options: Any,
) -> Dict[str, Any]:
    request = ParseRequest(
        text=text,
        anchor=anchor,
        timezone=timezone,
        language_hint=language_hint,
        country=country,
        options=ParseOptions(**options),
    )
    return parse_text(request).to_dict()


def first(data: Dict[str, Any]) -> Dict[str, Any]:
    assert data["results"], data
    return data["results"][0]


def warning_codes(data: Dict[str, Any]) -> List[str]:
    return [warning["code"] for warning in data["warnings"]]
