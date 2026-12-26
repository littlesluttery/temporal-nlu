"""Pydantic request models for the HTTP adapter (Pydantic v2 compatible)."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

from ..models import CalendarMode, GranularityOption, WeekStartDay
from ..options import ParseOptions, ParseRequest


class OptionsModel(BaseModel):
    calendar_mode: Literal["none", "workday_only", "holiday_only", "exclude_holidays"] = "none"
    include_past_candidates: bool = False
    max_results: int = Field(default=5, ge=1, le=50)
    granularity: Literal["auto", "day", "datetime"] = "auto"
    week_start_day: Literal["monday", "sunday"] = "monday"
    weekend_start_day: Optional[Literal["monday", "sunday"]] = None
    min_confidence: float = Field(default=0.5, ge=0.0, le=1.0)


class ParseRequestModel(BaseModel):
    text: str
    anchor: Optional[str] = None
    timezone: str = "Asia/Shanghai"
    language_hint: Optional[Literal["zh", "en"]] = None
    country: str = "CN"
    options: OptionsModel = Field(default_factory=OptionsModel)


def build_domain_request(payload: ParseRequestModel) -> ParseRequest:
    """Convert the transport model into the domain request."""

    raw_options = payload.options
    week_start = raw_options.weekend_start_day or raw_options.week_start_day
    options = ParseOptions(
        calendar_mode=CalendarMode(raw_options.calendar_mode),
        include_past_candidates=raw_options.include_past_candidates,
        max_results=raw_options.max_results,
        granularity=GranularityOption(raw_options.granularity),
        week_start_day=WeekStartDay(week_start),
        min_confidence=raw_options.min_confidence,
    )
    return ParseRequest(
        text=payload.text,
        anchor=payload.anchor,
        timezone=payload.timezone,
        language_hint=payload.language_hint,
        country=payload.country,
        options=options,
    )
