"""English rule pack (baseline coverage)."""

from __future__ import annotations

import re
from typing import List, Optional, Tuple

from .. import score
from ..ast_nodes import (
    Clock,
    FuzzyRange,
    MonthRange,
    NamedFestival,
    PeriodOfDay,
    RelativeDay,
    WeekRange,
    YearRange,
)
from ..lexicon import en as lexicon
from ..lexicon.schema import alternation
from ..models import Granularity
from ..numerals import parse_english_number
from .base import RegexRule, Rule, compile_pattern

_CASE_INSENSITIVE = re.IGNORECASE


def _phrase_pattern(phrases) -> str:
    return r"\b(?:{0})\b".format(alternation(phrases))


def _build_relative_day(match: re.Match) -> Optional[RelativeDay]:
    surface = match.group(0).lower()
    for phrase, offset in lexicon.RELATIVE_DAYS:
        if surface == phrase:
            return RelativeDay(offset)
    return None


def _build_period(match: re.Match) -> Optional[PeriodOfDay]:
    key = lexicon.PERIODS.get(match.group(0).lower())
    return None if key is None else PeriodOfDay(key)


def _build_week(match: re.Match) -> Optional[WeekRange]:
    offset = lexicon.WEEK_WORDS.get(match.group(0).lower())
    return None if offset is None else WeekRange(offset, "full")


def _build_weekend(match: re.Match) -> Optional[WeekRange]:
    offset = lexicon.WEEKEND_WORDS.get(match.group(0).lower())
    return None if offset is None else WeekRange(offset, "weekend")


def _build_month(match: re.Match) -> Optional[MonthRange]:
    offset = lexicon.MONTH_WORDS.get(match.group(0).lower())
    return None if offset is None else MonthRange(offset, "full")


def _build_year(match: re.Match) -> Optional[YearRange]:
    offset = lexicon.YEAR_WORDS.get(match.group(0).lower())
    return None if offset is None else YearRange(offset, "full")


def _build_clock_12(match: re.Match) -> Optional[Clock]:
    hour = int(match.group("h"))
    minute_raw = match.group("m")
    second_raw = match.group("s")
    minute = int(minute_raw) if minute_raw is not None else 0
    second = int(second_raw) if second_raw is not None else 0
    if not (1 <= hour <= 12 and 0 <= minute <= 59 and 0 <= second <= 59):
        return None
    ampm = match.group("ampm").lower()
    if ampm.startswith("a"):
        hour24 = 0 if hour == 12 else hour
    else:
        hour24 = 12 if hour == 12 else hour + 12
    if second_raw is not None:
        precision = Granularity.SECOND
    elif minute_raw is not None:
        precision = Granularity.MINUTE
    else:
        precision = Granularity.HOUR
    return Clock(hour24, minute, second, precision)


def _build_clock_24(match: re.Match) -> Optional[Clock]:
    hour, minute = int(match.group("h")), int(match.group("m"))
    second_raw = match.group("s")
    second = int(second_raw) if second_raw is not None else 0
    if not (0 <= hour <= 23 and 0 <= minute <= 59 and 0 <= second <= 59):
        return None
    precision = Granularity.SECOND if second_raw is not None else Granularity.MINUTE
    return Clock(hour, minute, second, precision)


def _build_past_n(match: re.Match) -> Optional[FuzzyRange]:
    count = parse_english_number(match.group("n"))
    unit = match.group("unit").lower()
    if count is None or count <= 0:
        return None
    return FuzzyRange("past_n", count, unit)


def _build_festival(match: re.Match) -> Optional[NamedFestival]:
    key = lexicon.FESTIVALS.get(match.group(0).lower())
    return None if key is None else NamedFestival(key)


def _build_rules() -> Tuple[Rule, ...]:
    rules: List[Rule] = []

    relative_phrases = [phrase for phrase, _offset in lexicon.RELATIVE_DAYS]
    rules.append(
        RegexRule(
            "en.relative_day",
            "en",
            88,
            score.RELATIVE_DAY,
            compile_pattern(_phrase_pattern(relative_phrases), _CASE_INSENSITIVE),
            _build_relative_day,
        )
    )
    rules.append(
        RegexRule(
            "en.period",
            "en",
            84,
            score.PERIOD,
            compile_pattern(_phrase_pattern(lexicon.PERIODS.keys()), _CASE_INSENSITIVE),
            _build_period,
        )
    )
    rules.append(
        RegexRule(
            "en.relative_week",
            "en",
            88,
            score.RELATIVE_WEEK,
            compile_pattern(_phrase_pattern(lexicon.WEEK_WORDS.keys()), _CASE_INSENSITIVE),
            _build_week,
        )
    )
    rules.append(
        RegexRule(
            "en.relative_week",
            "en",
            88,
            score.RELATIVE_WEEK,
            compile_pattern(_phrase_pattern(lexicon.WEEKEND_WORDS.keys()), _CASE_INSENSITIVE),
            _build_weekend,
        )
    )
    rules.append(
        RegexRule(
            "en.relative_month",
            "en",
            88,
            score.RELATIVE_MONTH,
            compile_pattern(_phrase_pattern(lexicon.MONTH_WORDS.keys()), _CASE_INSENSITIVE),
            _build_month,
        )
    )
    rules.append(
        RegexRule(
            "en.relative_year",
            "en",
            88,
            score.RELATIVE_YEAR,
            compile_pattern(_phrase_pattern(lexicon.YEAR_WORDS.keys()), _CASE_INSENSITIVE),
            _build_year,
        )
    )
    rules.append(
        RegexRule(
            "en.clock_12",
            "en",
            94,
            score.CLOCK_WITH_PERIOD,
            compile_pattern(
                r"(?<![\d:])(?P<h>\d{1,2})(?::(?P<m>\d{2})(?::(?P<s>\d{2}))?)?\s*"
                r"(?P<ampm>a\.?m\.?|p\.?m\.?)(?![A-Za-z])",
                _CASE_INSENSITIVE,
            ),
            _build_clock_12,
        )
    )
    rules.append(
        RegexRule(
            "en.clock_24",
            "en",
            94,
            score.CLOCK,
            compile_pattern(r"(?<![\d:])(?P<h>\d{1,2}):(?P<m>\d{2})(?::(?P<s>\d{2}))?(?!\d)"),
            _build_clock_24,
        )
    )
    rules.append(
        RegexRule(
            "en.past_n",
            "en",
            84,
            score.PAST_N,
            compile_pattern(
                r"\b(?:past|last)\s+(?P<n>\d+|a|one|two|three|four|five|six|seven|eight|nine|ten|"
                r"eleven|twelve|twenty|thirty)\s+(?P<unit>day|week|month|year)s?\b",
                _CASE_INSENSITIVE,
            ),
            _build_past_n,
        )
    )
    rules.append(
        RegexRule(
            "en.named_festival",
            "en",
            88,
            score.NAMED_FESTIVAL,
            compile_pattern(_phrase_pattern(lexicon.FESTIVALS.keys()), _CASE_INSENSITIVE),
            _build_festival,
        )
    )
    return tuple(rules)


RULES: Tuple[Rule, ...] = _build_rules()
