"""Chinese statutory holiday and make-up workday calendar.

The annual data reflects the State Council General Office announcements stored
under ``data/cn/<year>.json``. Years without data fall back to a plain
weekend rule and are reported by the service layer through
``CALENDAR_YEAR_NOT_COVERED``.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Dict, FrozenSet, List, Optional, Tuple

from ..models import DateSegment

_DATA_DIR = Path(__file__).resolve().parent / "data" / "cn"


@dataclass(frozen=True)
class _YearData:
    year: int
    holiday_names: Dict[date, str]
    makeup_workdays: FrozenSet[date]
    segments_by_name: Dict[str, Tuple[DateSegment, ...]]


@lru_cache(maxsize=None)
def _load_year(year: int) -> Optional[_YearData]:
    path = _DATA_DIR / "{0}.json".format(year)
    if not path.is_file():
        return None
    raw = json.loads(path.read_text(encoding="utf-8"))

    holiday_names: Dict[date, str] = {}
    grouped: Dict[str, List[DateSegment]] = {}
    for item in raw.get("holidays", []):
        start = date.fromisoformat(item["start"])
        end = date.fromisoformat(item["end"])
        segment = DateSegment(start, end)
        names = [item["name"]]
        names.extend(item.get("aliases", []))
        for name in names:
            grouped.setdefault(name, []).append(segment)
        cursor = start
        while cursor <= end:
            holiday_names[cursor] = item["name"]
            cursor += timedelta(days=1)

    makeup = frozenset(date.fromisoformat(value) for value in raw.get("makeup_workdays", []))
    segments = {name: tuple(items) for name, items in grouped.items()}
    return _YearData(
        year=year, holiday_names=holiday_names, makeup_workdays=makeup, segments_by_name=segments
    )


class CnCalendarProvider:
    """Mainland China statutory holidays with make-up workdays."""

    country = "CN"
    label = "中国"

    def covers(self, year: int) -> bool:
        return _load_year(year) is not None

    def is_holiday(self, day: date) -> bool:
        data = _load_year(day.year)
        return data is not None and day in data.holiday_names

    def is_workday(self, day: date) -> bool:
        data = _load_year(day.year)
        if data is None:
            return day.weekday() < 5
        if day in data.makeup_workdays:
            return True
        if day in data.holiday_names:
            return False
        return day.weekday() < 5

    def holiday_name(self, day: date) -> Optional[str]:
        data = _load_year(day.year)
        return None if data is None else data.holiday_names.get(day)

    def holiday_segments(self, name: str, year: int) -> Tuple[DateSegment, ...]:
        data = _load_year(year)
        if data is None:
            return ()
        return data.segments_by_name.get(name, ())
