"""Expression AST nodes produced by rules and consumed by the resolver."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from .models import Granularity


class Expr:
    """Marker base class for expression nodes."""


@dataclass(frozen=True)
class RelativeDay(Expr):
    offset: int


@dataclass(frozen=True)
class AbsoluteDay(Expr):
    year: Optional[int]
    month: int
    day: int


@dataclass(frozen=True)
class WeekRange(Expr):
    offset: int = 0
    part: str = "full"  # full | weekend


@dataclass(frozen=True)
class MonthRange(Expr):
    offset: int = 0
    part: str = "full"  # full | early | mid | late


@dataclass(frozen=True)
class YearRange(Expr):
    offset: int = 0
    part: str = "full"  # full | h1 | h2 | q1 | q2 | q3 | q4


@dataclass(frozen=True)
class PeriodOfDay(Expr):
    key: str


@dataclass(frozen=True)
class Clock(Expr):
    hour: int
    minute: int = 0
    second: int = 0
    precision: Granularity = Granularity.HOUR
    day_shift: int = 0


@dataclass(frozen=True)
class DayWithPeriod(Expr):
    day: Expr
    period: str


@dataclass(frozen=True)
class DayWithClock(Expr):
    day: Expr
    clock: Clock


@dataclass(frozen=True)
class TimeRange(Expr):
    left: Expr
    right: Expr


@dataclass(frozen=True)
class DayTimeRange(Expr):
    """A day anchor applied to a clock/period time range."""

    day: Expr
    time_range: TimeRange


@dataclass(frozen=True)
class DayRange(Expr):
    left: Expr
    right: Expr


@dataclass(frozen=True)
class FuzzyRange(Expr):
    key: str
    count: Optional[int] = None
    unit: Optional[str] = None


@dataclass(frozen=True)
class CountOffset(Expr):
    count: int
    unit: str  # day | week | month | year
    direction: str  # past | future


@dataclass(frozen=True)
class OpenRange(Expr):
    base: Expr


@dataclass(frozen=True)
class WorkdayRange(Expr):
    base: Expr


@dataclass(frozen=True)
class CnHoliday(Expr):
    name: str


@dataclass(frozen=True)
class NamedFestival(Expr):
    key: str  # christmas | thanksgiving | easter | new_year
