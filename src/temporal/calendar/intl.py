"""Rule-based international holiday calendars."""

from __future__ import annotations

import calendar
import json
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Tuple

from ..models import DateSegment

_DATA_DIR = Path(__file__).resolve().parent / "data" / "intl"
_AVAILABLE_COUNTRIES = ("US", "GB", "JP")

_WEEKDAYS = {
    "mon": 0,
    "tue": 1,
    "wed": 2,
    "thu": 3,
    "fri": 4,
    "sat": 5,
    "sun": 6,
}


def easter_sunday(year: int) -> date:
    """Anonymous Gregorian algorithm (Computus) returning Easter Sunday."""

    a = year % 19
    b = year // 100
    c = year % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    ell = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * ell) // 451
    month = (h + ell - 7 * m + 114) // 31
    day = ((h + ell - 7 * m + 114) % 31) + 1
    return date(year, month, day)


def nth_weekday(year: int, month: int, weekday: int, nth: int) -> Optional[date]:
    """Return the nth weekday of a month; negative ``nth`` counts backwards."""

    days_in_month = calendar.monthrange(year, month)[1]
    if nth >= 1:
        first_weekday = date(year, month, 1).weekday()
        day = 1 + (weekday - first_weekday) % 7 + 7 * (nth - 1)
        return date(year, month, day) if day <= days_in_month else None
    last_day = date(year, month, days_in_month)
    day = days_in_month - (last_day.weekday() - weekday) % 7 + 7 * (nth + 1)
    return date(year, month, day) if day >= 1 else None


@dataclass(frozen=True)
class IntlHolidayRule:
    key: str
    name: str
    kind: str  # fixed | nth_weekday | easter
    month: Optional[int] = None
    day: Optional[int] = None
    weekday: Optional[int] = None
    nth: Optional[int] = None
    offset: Optional[int] = None

    def resolve(self, year: int) -> Optional[date]:
        if self.kind == "fixed":
            assert self.month is not None and self.day is not None
            return date(year, self.month, self.day)
        if self.kind == "nth_weekday":
            assert self.month is not None and self.weekday is not None and self.nth is not None
            return nth_weekday(year, self.month, self.weekday, self.nth)
        if self.kind == "easter":
            offset = self.offset or 0
            return easter_sunday(year) + timedelta(days=offset)
        return None


def _load_rules(country: str) -> Tuple[str, Tuple[IntlHolidayRule, ...]]:
    path = _DATA_DIR / "{0}.json".format(country)
    raw = json.loads(path.read_text(encoding="utf-8"))
    rules: List[IntlHolidayRule] = []
    for item in raw.get("holidays", []):
        rules.append(
            IntlHolidayRule(
                key=item["key"],
                name=item["name"],
                kind=item["type"],
                month=item.get("month"),
                day=item.get("day"),
                weekday=_WEEKDAYS.get(item.get("weekday", "")) if "weekday" in item else None,
                nth=item.get("nth"),
                offset=item.get("offset"),
            )
        )
    return raw.get("label", country), tuple(rules)


class IntlCalendarProvider:
    """Holiday calendar computed from declarative rules for one country."""

    def __init__(self, country: str, label: str, rules: Iterable[IntlHolidayRule]) -> None:
        self.country = country
        self.label = label
        self._rules = tuple(rules)
        self._year_cache: Dict[int, Dict[date, str]] = {}

    @classmethod
    def from_country(cls, country: str) -> "IntlCalendarProvider":
        label, rules = _load_rules(country)
        return cls(country, label, rules)

    def covers(self, year: int) -> bool:
        return True

    def _year_map(self, year: int) -> Dict[date, str]:
        cached = self._year_cache.get(year)
        if cached is not None:
            return cached
        mapping: Dict[date, str] = {}
        for rule in self._rules:
            resolved = rule.resolve(year)
            if resolved is not None:
                mapping[resolved] = rule.name
        self._year_cache[year] = mapping
        return mapping

    def is_holiday(self, day: date) -> bool:
        return day in self._year_map(day.year)

    def is_workday(self, day: date) -> bool:
        return day.weekday() < 5 and not self.is_holiday(day)

    def holiday_name(self, day: date) -> Optional[str]:
        return self._year_map(day.year).get(day)

    def holiday_segments(self, name: str, year: int) -> Tuple[DateSegment, ...]:
        matched = sorted(day for day, holiday in self._year_map(year).items() if holiday == name)
        segments: List[DateSegment] = []
        for day in matched:
            if segments and segments[-1].end + timedelta(days=1) == day:
                segments[-1] = DateSegment(segments[-1].start, day)
            else:
                segments.append(DateSegment(day, day))
        return tuple(segments)


def _festival_christmas(year: int) -> date:
    return date(year, 12, 25)


def _festival_thanksgiving(year: int) -> date:
    resolved = nth_weekday(year, 11, 3, 4)
    assert resolved is not None
    return resolved


def _festival_new_year(year: int) -> date:
    return date(year, 1, 1)


_FESTIVALS: Dict[str, Callable[[int], date]] = {
    "christmas": _festival_christmas,
    "thanksgiving": _festival_thanksgiving,
    "easter": easter_sunday,
    "new_year": _festival_new_year,
}


def festival_date(key: str, year: int) -> Optional[date]:
    resolver = _FESTIVALS.get(key)
    return None if resolver is None else resolver(year)


def available_countries() -> Tuple[str, ...]:
    return _AVAILABLE_COUNTRIES
