"""Parse orchestration: scanning, composition, overlap resolution, calendar."""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from typing import Any, List, Optional, Sequence, Tuple

from .calendar import get_provider
from .calendar.provider import CalendarProvider
from .errors import RequestValidationError
from .models import (
    CalendarApplied,
    CalendarMode,
    DateSegment,
    Granularity,
    GranularityOption,
    ParsedItem,
    ParseResponse,
    ResultType,
    WarningEntry,
)
from .options import MAX_TEXT_LENGTH, ParseOptions, ParseRequest, parse_anchor
from .resolver import Resolution, ResolveContext, resolve_all
from .rules import RULES_BY_LANGUAGE, Candidate, compose
from .timezones import get_zone, localize_local

_CJK_PATTERN = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")

_FULLWIDTH = {ord("０") + index: ord("0") + index for index in range(10)}
_FULLWIDTH.update(
    {
        ord("："): ord(":"),
        ord("－"): ord("-"),
        ord("～"): ord("~"),
        ord("　"): ord(" "),
        ord("．"): ord("."),
    }
)
_NORMALIZE_TABLE = str.maketrans(_FULLWIDTH)


def normalize_text(text: str) -> str:
    """Normalize full-width digits/punctuation without changing offsets."""

    return text.translate(_NORMALIZE_TABLE)


def _select_languages(text: str, hint: Optional[str] = None) -> List[str]:
    if hint is not None:
        return [hint]
    primary = "zh" if _CJK_PATTERN.search(text) else "en"
    secondary = "en" if primary == "zh" else "zh"
    return [primary, secondary]


def _resolve_overlaps(candidates: Sequence[Candidate]) -> List[Candidate]:
    ordered = sorted(candidates, key=lambda item: (-item.priority, -item.length, -item.confidence))
    accepted: List[Candidate] = []
    occupied: List[Tuple[int, int]] = []
    for candidate in ordered:
        overlaps = any(candidate.start < end and start < candidate.end for start, end in occupied)
        if overlaps:
            continue
        accepted.append(candidate)
        occupied.append((candidate.start, candidate.end))
    accepted.sort(key=lambda item: (item.start, item.end))
    return accepted


def _midnight(day: date, tz: Any) -> datetime:
    resolved, _codes = localize_local(day.year, day.month, day.day, 0, 0, tz)
    return resolved


@dataclass
class _FilteredDays:
    segments: List[DateSegment]
    excluded: List[date]
    missing_years: List[int]


def _calendar_filter(
    start_day: date, end_day_exclusive: date, mode: CalendarMode, provider: CalendarProvider
) -> _FilteredDays:
    days: List[date] = []
    cursor = start_day
    while cursor < end_day_exclusive:
        days.append(cursor)
        cursor += timedelta(days=1)

    missing_years = sorted({day.year for day in days if not provider.covers(day.year)})
    kept: List[date] = []
    excluded: List[date] = []
    for day in days:
        if mode is CalendarMode.WORKDAY_ONLY:
            keep = provider.is_workday(day)
        elif mode is CalendarMode.HOLIDAY_ONLY:
            keep = provider.is_holiday(day)
        else:
            keep = not provider.is_holiday(day)
        if keep:
            kept.append(day)
        elif mode in (
            CalendarMode.WORKDAY_ONLY,
            CalendarMode.EXCLUDE_HOLIDAYS,
        ) and provider.is_holiday(day):
            excluded.append(day)

    segments: List[DateSegment] = []
    for day in kept:
        if segments and segments[-1].end + timedelta(days=1) == day:
            segments[-1] = DateSegment(segments[-1].start, day)
        else:
            segments.append(DateSegment(day, day))
    return _FilteredDays(segments=segments, excluded=excluded, missing_years=missing_years)


def _calendar_note(mode: CalendarMode, provider: CalendarProvider) -> str:
    if provider.country == "CN":
        if mode is CalendarMode.WORKDAY_ONLY:
            return "该区间已按中国法定工作日历过滤"
        if mode is CalendarMode.HOLIDAY_ONLY:
            return "该区间已按中国法定节假日日历过滤"
        if mode is CalendarMode.EXCLUDE_HOLIDAYS:
            return "该区间已排除中国法定节假日"
    return "该区间已按 {label} 日历过滤（{mode}）".format(label=provider.label, mode=mode.value)


def _apply_granularity_option(item: ParsedItem, options: ParseOptions, tz: Any) -> ParsedItem:
    if options.granularity in (GranularityOption.AUTO, GranularityOption.DATETIME):
        return item
    if item.type is ResultType.SET:
        return replace(item, granularity=Granularity.DAY)

    start_day = item.start.date()
    new_start = _midnight(start_day, tz)
    if item.end is None:
        new_end = None
    else:
        if item.type is ResultType.POINT:
            end_day_exclusive = start_day + timedelta(days=1)
        else:
            end_day_exclusive = (item.end - timedelta(microseconds=1)).date() + timedelta(days=1)
        new_end = _midnight(end_day_exclusive, tz)
    return replace(
        item,
        type=ResultType.RANGE,
        start=new_start,
        end=new_end,
        granularity=Granularity.DAY,
    )


def _plain_item(
    matched_text: str,
    candidate: Candidate,
    resolution: Resolution,
    options: ParseOptions,
    tz: Any,
) -> ParsedItem:
    end = resolution.start if resolution.shape is ResultType.POINT else resolution.end
    item = ParsedItem(
        matched_text=matched_text,
        type=resolution.shape,
        start=resolution.start,
        end=end,
        granularity=resolution.granularity,
        confidence=candidate.confidence,
        source=candidate.source,
    )
    return _apply_granularity_option(item, options, tz)


def _calendar_item(
    matched_text: str,
    candidate: Candidate,
    filtered: _FilteredDays,
    mode: CalendarMode,
    provider: CalendarProvider,
    options: ParseOptions,
    tz: Any,
) -> ParsedItem:
    segments = filtered.segments
    first, last = segments[0], segments[-1]
    applied = CalendarApplied(
        mode=mode,
        country=provider.country,
        excluded_dates=tuple(filtered.excluded),
        note=_calendar_note(mode, provider),
    )
    item_type = ResultType.RANGE if len(segments) == 1 else ResultType.SET
    item = ParsedItem(
        matched_text=matched_text,
        type=item_type,
        start=_midnight(first.start, tz),
        end=_midnight(last.end + timedelta(days=1), tz),
        granularity=Granularity.DAY,
        confidence=candidate.confidence,
        source=candidate.source,
        calendar_applied=applied,
        segments=tuple(segments) if item_type is ResultType.SET else (),
    )
    return _apply_granularity_option(item, options, tz)


def _items_for_resolution(
    matched_text: str,
    candidate: Candidate,
    resolution: Resolution,
    options: ParseOptions,
    provider: CalendarProvider,
    tz: Any,
    warnings: List[WarningEntry],
) -> List[ParsedItem]:
    effective_mode = (
        CalendarMode.WORKDAY_ONLY if resolution.force_workday else options.calendar_mode
    )
    if effective_mode is not CalendarMode.NONE and resolution.end is not None:
        start_day = resolution.start.date()
        end_day_exclusive = (resolution.end - timedelta(microseconds=1)).date() + timedelta(days=1)
        filtered = _calendar_filter(start_day, end_day_exclusive, effective_mode, provider)
        if filtered.missing_years:
            warnings.append(
                WarningEntry(
                    code="CALENDAR_YEAR_NOT_COVERED",
                    message="calendar data missing for year(s): {0}".format(
                        ", ".join(str(year) for year in filtered.missing_years)
                    ),
                    matched_text=matched_text,
                )
            )
        if not filtered.segments:
            warnings.append(
                WarningEntry(
                    code="EMPTY_AFTER_CALENDAR_FILTER",
                    message="no dates remain after calendar filtering",
                    matched_text=matched_text,
                )
            )
            return []
        return [
            _calendar_item(matched_text, candidate, filtered, effective_mode, provider, options, tz)
        ]
    return [_plain_item(matched_text, candidate, resolution, options, tz)]


def parse_text(request: ParseRequest) -> ParseResponse:
    """Parse every time expression in ``request.text`` and return structured results."""

    if not isinstance(request, ParseRequest):
        raise RequestValidationError("INVALID_REQUEST", "request must be a ParseRequest")

    text = request.text
    if not isinstance(text, str) or not text.strip():
        raise RequestValidationError("INVALID_TEXT", "text must be a non-empty string", "text")
    if len(text) > MAX_TEXT_LENGTH:
        raise RequestValidationError(
            "TEXT_TOO_LONG",
            "text exceeds {0} characters".format(MAX_TEXT_LENGTH),
            "text",
        )

    hint = request.language_hint
    if hint is not None and hint not in ("zh", "en"):
        raise RequestValidationError(
            "INVALID_LANGUAGE_HINT",
            "language_hint must be 'zh', 'en' or omitted",
            "language_hint",
        )

    options = request.options.validated()
    tz = get_zone(request.timezone)
    provider = get_provider(request.country or "")
    anchor_local, warnings = parse_anchor(request.anchor, request.timezone)
    warnings = list(warnings)

    context = ResolveContext(
        anchor=anchor_local,
        tz=tz,
        options=options,
        provider=provider,
        warnings=warnings,
    )

    normalized = normalize_text(text)
    atoms: List[Candidate] = []
    for language in _select_languages(text, hint):
        for rule in RULES_BY_LANGUAGE[language]:
            atoms.extend(rule.find(normalized))

    composed = compose(atoms, normalized) if atoms else []
    accepted = _resolve_overlaps(atoms + composed)

    pending: List[ParsedItem] = []
    for candidate in accepted:
        matched_text = text[candidate.start : candidate.end]
        for resolution in resolve_all(candidate.expr, context, matched_text):
            pending.extend(
                _items_for_resolution(
                    matched_text,
                    candidate,
                    resolution,
                    options,
                    provider,
                    tz,
                    warnings,
                )
            )

    if len(pending) > options.max_results:
        pending = pending[: options.max_results]
        warnings.append(
            WarningEntry(
                code="MAX_RESULTS_TRUNCATED",
                message="results truncated to max_results={0}".format(options.max_results),
            )
        )

    results: List[ParsedItem] = []
    for index, item in enumerate(pending):
        results.append(item)
        if item.confidence < options.min_confidence:
            warnings.append(
                WarningEntry(
                    code="LOW_CONFIDENCE",
                    message="confidence below threshold {0}".format(options.min_confidence),
                    matched_text=item.matched_text,
                    result_index=index,
                )
            )

    return ParseResponse(
        request_id="req_{0}".format(uuid.uuid4().hex[:12]),
        anchor_used=anchor_local,
        timezone=request.timezone,
        results=tuple(results),
        warnings=tuple(warnings),
    )
