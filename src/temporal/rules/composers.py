"""Composers that combine adjacent or connected atom candidates into expressions."""

from __future__ import annotations

import re
from typing import List

from .. import score
from ..ast_nodes import (
    AbsoluteDay,
    Clock,
    DayRange,
    DayTimeRange,
    DayWithClock,
    DayWithPeriod,
    MonthRange,
    OpenRange,
    PeriodOfDay,
    RelativeDay,
    TimeRange,
    WeekRange,
    WorkdayRange,
    YearRange,
)
from .base import Candidate

DAY_ANCHORS = (RelativeDay, AbsoluteDay)
DAY_LEVEL = (RelativeDay, AbsoluteDay, WeekRange, MonthRange, YearRange)
TIME_ENDPOINTS = (Clock, PeriodOfDay)

_CONNECTOR = re.compile(r"^\s*(?:到|至|~|～|—|–|-|to|until|till|through)\s*$", re.IGNORECASE)
_LEADING_FROM = re.compile(r"(?:从|\bfrom\s+)\s*$", re.IGNORECASE)
_LEADING_CN_FROM = re.compile(r"从\s*$")
_SUFFIX_OPEN = re.compile(r"^\s*(?:开始|起)")
_WORKDAY_SUFFIX = re.compile(r"^\s*工作日")
_ADJACENT = re.compile(r"^\s*$")
_DATE_CLOCK_GAP = re.compile(r"^\s*[Tt]?\s*$")


def _language_of(candidate: Candidate) -> str:
    return candidate.source.split(".", 1)[0]


def _pairs_with_gap(atoms: List[Candidate], text: str, max_gap: int = 10):
    for index, left in enumerate(atoms):
        for right in atoms[index + 1 :]:
            if right.start < left.end:
                continue
            gap = right.start - left.end
            if gap > max_gap:
                break
            yield left, right, text[left.end : right.start]


def _compose_day_period(atoms: List[Candidate], text: str) -> List[Candidate]:
    composed = []
    for left, right, between in _pairs_with_gap(atoms, text):
        if not (isinstance(left.expr, DAY_ANCHORS) and isinstance(right.expr, PeriodOfDay)):
            continue
        if not _ADJACENT.match(between):
            continue
        expr = DayWithPeriod(left.expr, right.expr.key)
        composed.append(
            Candidate(
                left.start,
                right.end,
                expr,
                max(left.priority, right.priority) + 6,
                score.COMPOSED_DAY_PERIOD,
                "{0}.day_period".format(_language_of(left)),
            )
        )
    return composed


def _compose_day_clock(atoms: List[Candidate], text: str) -> List[Candidate]:
    composed = []
    for left, right, between in _pairs_with_gap(atoms, text):
        if not (isinstance(left.expr, DAY_ANCHORS) and isinstance(right.expr, Clock)):
            continue
        if not _DATE_CLOCK_GAP.match(between):
            continue
        expr = DayWithClock(left.expr, right.expr)
        composed.append(
            Candidate(
                left.start,
                right.end,
                expr,
                max(left.priority, right.priority) + 4,
                score.COMPOSED_DAY_CLOCK,
                "{0}.day_clock".format(_language_of(left)),
            )
        )
    return composed


def _span_start_with_from(text: str, left_start: int) -> int:
    match = _LEADING_FROM.search(text[:left_start])
    return left_start if match is None else match.start()


def _compose_time_range(atoms: List[Candidate], text: str) -> List[Candidate]:
    composed = []
    for left, right, between in _pairs_with_gap(atoms, text):
        if not (isinstance(left.expr, TIME_ENDPOINTS) and isinstance(right.expr, TIME_ENDPOINTS)):
            continue
        if not _CONNECTOR.match(between):
            continue
        expr = TimeRange(left.expr, right.expr)
        composed.append(
            Candidate(
                _span_start_with_from(text, left.start),
                right.end,
                expr,
                max(left.priority, right.priority) + 4,
                score.COMPOSED_TIME_RANGE,
                "{0}.time_range".format(_language_of(left)),
            )
        )
    return composed


def _compose_day_time_range(atoms: List[Candidate], text: str) -> List[Candidate]:
    composed = []
    for left, right, between in _pairs_with_gap(atoms, text):
        if not (isinstance(left.expr, DAY_ANCHORS) and isinstance(right.expr, TimeRange)):
            continue
        if not _DATE_CLOCK_GAP.match(between):
            continue
        expr = DayTimeRange(left.expr, right.expr)
        composed.append(
            Candidate(
                left.start,
                right.end,
                expr,
                max(left.priority, right.priority) + 4,
                score.COMPOSED_DAY_TIME_RANGE,
                "{0}.day_time_range".format(_language_of(left)),
            )
        )
    return composed


def _compose_day_range(atoms: List[Candidate], text: str) -> List[Candidate]:
    composed = []
    for left, right, between in _pairs_with_gap(atoms, text):
        if not (isinstance(left.expr, DAY_LEVEL) and isinstance(right.expr, DAY_LEVEL)):
            continue
        if not _CONNECTOR.match(between):
            continue
        expr = DayRange(left.expr, right.expr)
        composed.append(
            Candidate(
                _span_start_with_from(text, left.start),
                right.end,
                expr,
                max(left.priority, right.priority) + 4,
                min(left.confidence, right.confidence),
                "{0}.day_range".format(_language_of(left)),
            )
        )
    return composed


def _compose_workday(atoms: List[Candidate], text: str) -> List[Candidate]:
    composed = []
    for atom in atoms:
        if not isinstance(atom.expr, (WeekRange, MonthRange, YearRange)):
            continue
        match = _WORKDAY_SUFFIX.match(text[atom.end :])
        if match is None:
            continue
        expr = WorkdayRange(atom.expr)
        composed.append(
            Candidate(
                atom.start,
                atom.end + match.end(),
                expr,
                atom.priority + 6,
                score.COMPOSED_WORKDAY,
                "{0}.workday".format(_language_of(atom)),
            )
        )
    return composed


def _compose_open_range(atoms: List[Candidate], text: str) -> List[Candidate]:
    composed = []
    for atom in atoms:
        suffix = _SUFFIX_OPEN.match(text[atom.end :])
        if suffix is None:
            continue
        start = atom.start
        prefix_match = _LEADING_CN_FROM.search(text[: atom.start])
        if prefix_match is not None:
            start = prefix_match.start()
        expr = OpenRange(atom.expr)
        composed.append(
            Candidate(
                start,
                atom.end + suffix.end(),
                expr,
                atom.priority + 3,
                max(atom.confidence - score.OPEN_RANGE_PENALTY, 0.0),
                "{0}.open_range".format(_language_of(atom)),
            )
        )
    return composed


def compose(atoms: List[Candidate], text: str) -> List[Candidate]:
    """Return every composed candidate derived from ``atoms``."""

    ordered = sorted(atoms, key=lambda candidate: (candidate.start, -candidate.length))
    composed: List[Candidate] = []
    composed.extend(_compose_day_period(ordered, text))
    composed.extend(_compose_day_clock(ordered, text))
    time_ranges = _compose_time_range(ordered, text)
    composed.extend(time_ranges)
    with_time_ranges = sorted(
        ordered + time_ranges, key=lambda candidate: (candidate.start, -candidate.length)
    )
    composed.extend(_compose_day_time_range(with_time_ranges, text))
    composed.extend(_compose_day_range(ordered, text))
    composed.extend(_compose_workday(ordered, text))
    composed.extend(_compose_open_range(ordered, text))
    return composed
