"""Resolve expression AST nodes against an anchor and timezone."""

from __future__ import annotations

import calendar as calendar_module
from dataclasses import dataclass, replace
from datetime import date, datetime, time, timedelta
from typing import Any, Dict, List, Optional, Tuple

from .ast_nodes import (
    AbsoluteDay,
    Clock,
    CnHoliday,
    CountOffset,
    DayRange,
    DayTimeRange,
    DayWithClock,
    DayWithPeriod,
    Expr,
    FuzzyRange,
    MonthRange,
    NamedFestival,
    OpenRange,
    PeriodOfDay,
    RelativeDay,
    TimeRange,
    WeekRange,
    WorkdayRange,
    YearRange,
)
from .calendar import get_provider
from .calendar.intl import festival_date
from .calendar.provider import CalendarProvider
from .models import DateSegment, Granularity, ResultType, WarningEntry, WeekStartDay
from .options import ParseOptions
from .timezones import localize_local

PERIOD_RANGES: Dict[str, Tuple[int, int, int, int]] = {
    "凌晨": (0, 0, 5, 0),
    "清晨": (5, 0, 8, 0),
    "早上": (5, 0, 9, 0),
    "上午": (8, 0, 12, 0),
    "中午": (11, 0, 13, 0),
    "下午": (13, 0, 18, 0),
    "傍晚": (18, 0, 19, 0),
    "晚上": (19, 0, 23, 0),
    "深夜": (23, 0, 24, 0),
    "morning": (5, 0, 12, 0),
    "afternoon": (12, 0, 18, 0),
    "evening": (18, 0, 22, 0),
    "night": (22, 0, 24, 0),
}

PERIOD_POINTS: Dict[str, Tuple[int, int]] = {
    "午夜": (0, 0),
    "noon": (12, 0),
    "midnight": (0, 0),
}

TIME_ENDPOINTS = (Clock, PeriodOfDay)

# (start_spec, end_spec) where each spec is (amount, unit); end date is inclusive.
FUZZY_PAST: Dict[str, Tuple[Tuple[int, str], Tuple[int, str]]] = {
    "前两天": ((-3, "day"), (-1, "day")),
    "前两三天": ((-3, "day"), (-1, "day")),
    "前几天": ((-5, "day"), (-2, "day")),
    "前几日": ((-5, "day"), (-2, "day")),
    "前几周": ((-5, "week"), (-2, "week")),
    "前几个星期": ((-5, "week"), (-2, "week")),
    "前几个月": ((-150, "day"), (-60, "day")),
    "一两周前": ((-3, "week"), (-1, "week")),
    "两三个月前": ((-90, "day"), (-30, "day")),
    "一两年前": ((-3, "year"), (-1, "year")),
}

# Start spec relative to the anchor date; the window always includes the anchor day.
FUZZY_ROLLING: Dict[str, Tuple[int, str]] = {
    "近几天": (-5, "day"),
    "最近几天": (-5, "day"),
    "近几周": (-5, "week"),
    "最近几周": (-5, "week"),
    "近几个月": (-150, "day"),
    "最近几个月": (-150, "day"),
    "近半年": (-6, "month"),
    "最近半年": (-6, "month"),
    "近一年": (-1, "year"),
    "最近一年": (-1, "year"),
}


@dataclass(frozen=True)
class Resolution:
    """Resolved interval prior to serialization and calendar filtering."""

    start: datetime
    end: Optional[datetime]
    shape: ResultType
    granularity: Granularity
    force_workday: bool = False


@dataclass
class ResolveContext:
    """Per-request resolution context collecting warnings."""

    anchor: datetime
    tz: Any
    options: ParseOptions
    provider: CalendarProvider
    warnings: List[WarningEntry]

    def warn(self, code: str, message: str, matched_text: Optional[str] = None) -> None:
        self.warnings.append(WarningEntry(code=code, message=message, matched_text=matched_text))

    def at(
        self,
        day: date,
        hour: int = 0,
        minute: int = 0,
        second: int = 0,
        matched_text: Optional[str] = None,
    ) -> datetime:
        resolved, codes = localize_local(
            day.year, day.month, day.day, hour, minute, self.tz, second
        )
        for code in codes:
            message = (
                "local time falls into a DST gap and was shifted forward"
                if code == "DST_NONEXISTENT_LOCAL_TIME"
                else "local time is ambiguous due to DST; fold=0 was chosen"
            )
            self.warn(code, message, matched_text)
        return resolved

    def locate(self, naive: datetime, matched_text: Optional[str] = None) -> datetime:
        return self.at(
            naive.date(), naive.hour, naive.minute, naive.second, matched_text=matched_text
        )


def add_months(day: date, months: int) -> date:
    total = day.year * 12 + (day.month - 1) + months
    year, month_zero = divmod(total, 12)
    month = month_zero + 1
    last_day = calendar_module.monthrange(year, month)[1]
    return date(year, month, min(day.day, last_day))


def add_years(day: date, years: int) -> date:
    try:
        return day.replace(year=day.year + years)
    except ValueError:
        return date(day.year + years, 2, 28)


def shift_date(day: date, amount: int, unit: str) -> date:
    if unit == "day":
        return day + timedelta(days=amount)
    if unit == "week":
        return day + timedelta(weeks=amount)
    if unit == "month":
        return add_months(day, amount)
    if unit == "year":
        return add_years(day, amount)
    raise ValueError("Unsupported unit: {0}".format(unit))


def _day_range(
    start_day: date, end_day_exclusive: date, ctx: ResolveContext, matched: str
) -> Resolution:
    return Resolution(
        start=ctx.at(start_day, matched_text=matched),
        end=ctx.at(end_day_exclusive, matched_text=matched),
        shape=ResultType.RANGE,
        granularity=Granularity.DAY,
    )


def _single_day_range(day: date, ctx: ResolveContext, matched: str) -> Resolution:
    return _day_range(day, day + timedelta(days=1), ctx, matched)


def _week_start(anchor_day: date, offset: int, week_start: WeekStartDay) -> date:
    if week_start == WeekStartDay.SUNDAY:
        days_since_sunday = (anchor_day.weekday() + 1) % 7
        base = anchor_day - timedelta(days=days_since_sunday)
    else:
        base = anchor_day - timedelta(days=anchor_day.weekday())
    return base + timedelta(weeks=offset)


def _resolve_single_day(expr: Expr, ctx: ResolveContext) -> Optional[date]:
    if isinstance(expr, RelativeDay):
        return ctx.anchor.date() + timedelta(days=expr.offset)
    if isinstance(expr, AbsoluteDay):
        year = expr.year if expr.year is not None else ctx.anchor.year
        try:
            return date(year, expr.month, expr.day)
        except ValueError:
            return None
    return None


def _period_resolution(
    key: str, ctx: ResolveContext, matched: str, day: Optional[date] = None
) -> Optional[Resolution]:
    target_day = day if day is not None else ctx.anchor.date()
    if key in PERIOD_POINTS:
        hour, minute = PERIOD_POINTS[key]
        point = ctx.at(target_day, hour, minute, matched_text=matched)
        return Resolution(point, point, ResultType.POINT, Granularity.HOUR)
    if key not in PERIOD_RANGES:
        return None
    start_hour, start_minute, end_hour, end_minute = PERIOD_RANGES[key]
    start = ctx.at(target_day, start_hour, start_minute, matched_text=matched)
    if end_hour == 24:
        end = ctx.at(target_day + timedelta(days=1), 0, 0, matched_text=matched)
    else:
        end = ctx.at(target_day, end_hour, end_minute, matched_text=matched)
    return Resolution(start, end, ResultType.RANGE, Granularity.HOUR)


def _time_bounds(expr: Expr) -> Optional[Tuple[int, int, Granularity]]:
    """Return ``(start_second, end_second, granularity)`` relative to base midnight."""

    if isinstance(expr, Clock):
        second = expr.day_shift * 86400 + expr.hour * 3600 + expr.minute * 60 + expr.second
        return second, second, expr.precision
    if isinstance(expr, PeriodOfDay):
        if expr.key in PERIOD_POINTS:
            hour, minute = PERIOD_POINTS[expr.key]
            value = hour * 3600 + minute * 60
            return value, value, Granularity.HOUR
        if expr.key in PERIOD_RANGES:
            start_hour, start_minute, end_hour, end_minute = PERIOD_RANGES[expr.key]
            return (
                start_hour * 3600 + start_minute * 60,
                end_hour * 3600 + end_minute * 60,
                Granularity.HOUR,
            )
    return None


def _resolve_time_range(
    time_range: TimeRange,
    ctx: ResolveContext,
    matched: str,
    base_day: Optional[date] = None,
) -> Optional[Resolution]:
    left = _time_bounds(time_range.left)
    right = _time_bounds(time_range.right)
    if left is None or right is None:
        return None
    start_second = left[0]
    end_second = right[1]
    if end_second <= start_second:
        end_second += 86400
    day = base_day if base_day is not None else ctx.anchor.date()
    base_midnight = datetime.combine(day, time.min)
    start_dt = ctx.locate(base_midnight + timedelta(seconds=start_second), matched)
    end_dt = ctx.locate(base_midnight + timedelta(seconds=end_second), matched)
    return Resolution(start_dt, end_dt, ResultType.RANGE, Granularity.SECOND)


def _resolve_fuzzy(expr: FuzzyRange, ctx: ResolveContext, matched: str) -> Optional[Resolution]:
    anchor_day = ctx.anchor.date()
    if expr.key == "past_n":
        if expr.count is None or expr.unit is None or expr.count <= 0:
            return None
        start_day = shift_date(anchor_day, -expr.count, expr.unit)
        end_day = anchor_day
        return _day_range(start_day, end_day + timedelta(days=1), ctx, matched)

    past_spec = FUZZY_PAST.get(expr.key)
    if past_spec is not None:
        start_day = shift_date(anchor_day, past_spec[0][0], past_spec[0][1])
        end_day = shift_date(anchor_day, past_spec[1][0], past_spec[1][1])
    else:
        rolling_spec = FUZZY_ROLLING.get(expr.key)
        if rolling_spec is None:
            return None
        start_day = shift_date(anchor_day, rolling_spec[0], rolling_spec[1])
        end_day = anchor_day
    if start_day > end_day:
        return None
    return _day_range(start_day, end_day + timedelta(days=1), ctx, matched)


def _resolve_one(expr: Expr, ctx: ResolveContext, matched: str) -> Optional[Resolution]:
    if isinstance(expr, RelativeDay):
        return _single_day_range(ctx.anchor.date() + timedelta(days=expr.offset), ctx, matched)

    if isinstance(expr, AbsoluteDay):
        day = _resolve_single_day(expr, ctx)
        return None if day is None else _single_day_range(day, ctx, matched)

    if isinstance(expr, WeekRange):
        week_start_day = _week_start(ctx.anchor.date(), expr.offset, ctx.options.week_start_day)
        if expr.part == "weekend":
            saturday = week_start_day + timedelta(days=(5 - week_start_day.weekday()) % 7)
            return _day_range(saturday, saturday + timedelta(days=2), ctx, matched)
        return _day_range(week_start_day, week_start_day + timedelta(days=7), ctx, matched)

    if isinstance(expr, MonthRange):
        base = date(ctx.anchor.year, ctx.anchor.month, 1)
        target = add_months(base, expr.offset)
        next_month = add_months(target, 1)
        if expr.part == "full":
            return _day_range(target, next_month, ctx, matched)
        last_day = (next_month - timedelta(days=1)).day
        if expr.part == "early":
            start = target
            end = date(target.year, target.month, 11) if last_day >= 11 else next_month
        elif expr.part == "mid":
            start = date(target.year, target.month, 11) if last_day >= 11 else next_month
            end = date(target.year, target.month, 21) if last_day >= 21 else next_month
        else:  # late
            start = date(target.year, target.month, 21) if last_day >= 21 else next_month
            end = next_month
        if start >= end:
            return None
        return _day_range(start, end, ctx, matched)

    if isinstance(expr, YearRange):
        year = ctx.anchor.year + expr.offset
        year_start = date(year, 1, 1)
        next_year_start = date(year + 1, 1, 1)
        if expr.part == "full":
            return _day_range(year_start, next_year_start, ctx, matched)
        if expr.part == "h1":
            return _day_range(year_start, date(year, 7, 1), ctx, matched)
        if expr.part == "h2":
            return _day_range(date(year, 7, 1), next_year_start, ctx, matched)
        if expr.part.startswith("q"):
            quarter = int(expr.part[1:])
            start_month = 1 + 3 * (quarter - 1)
            start = date(year, start_month, 1)
            end_month = start_month + 3
            end = date(year, end_month, 1) if end_month <= 12 else date(year + 1, 1, 1)
            return _day_range(start, end, ctx, matched)
        return None

    if isinstance(expr, PeriodOfDay):
        return _period_resolution(expr.key, ctx, matched)

    if isinstance(expr, Clock):
        target_day = ctx.anchor.date() + timedelta(days=expr.day_shift)
        point = ctx.at(target_day, expr.hour, expr.minute, expr.second, matched_text=matched)
        return Resolution(point, point, ResultType.POINT, expr.precision)

    if isinstance(expr, DayWithClock):
        day = _resolve_single_day(expr.day, ctx)
        if day is None:
            return None
        target_day = day + timedelta(days=expr.clock.day_shift)
        point = ctx.at(
            target_day,
            expr.clock.hour,
            expr.clock.minute,
            expr.clock.second,
            matched_text=matched,
        )
        return Resolution(point, point, ResultType.POINT, expr.clock.precision)

    if isinstance(expr, DayWithPeriod):
        day = _resolve_single_day(expr.day, ctx)
        if day is None:
            return None
        return _period_resolution(expr.period, ctx, matched, day=day)

    if isinstance(expr, TimeRange):
        return _resolve_time_range(expr, ctx, matched)

    if isinstance(expr, DayTimeRange):
        day = _resolve_single_day(expr.day, ctx)
        if day is None:
            return None
        return _resolve_time_range(expr.time_range, ctx, matched, base_day=day)

    if isinstance(expr, DayRange):
        left_res = _resolve_one(expr.left, ctx, matched)
        right_res = _resolve_one(expr.right, ctx, matched)
        if left_res is None or right_res is None:
            return None
        return Resolution(left_res.start, right_res.end, ResultType.RANGE, Granularity.DAY)

    if isinstance(expr, FuzzyRange):
        return _resolve_fuzzy(expr, ctx, matched)

    if isinstance(expr, CountOffset):
        if expr.count <= 0:
            return None
        sign = -1 if expr.direction == "past" else 1
        target = shift_date(ctx.anchor.date(), sign * expr.count, expr.unit)
        return _single_day_range(target, ctx, matched)

    if isinstance(expr, OpenRange):
        base = resolve_all(expr.base, ctx, matched)
        if not base:
            return None
        first = base[0]
        ctx.warn("OPEN_INTERVAL", "open-ended interval has no end", matched)
        return replace(first, end=None, shape=ResultType.RANGE)

    if isinstance(expr, WorkdayRange):
        base = resolve_all(expr.base, ctx, matched)
        if not base:
            return None
        return replace(base[0], force_workday=True)

    return None


def _resolve_cn_holiday(
    expr: CnHoliday, ctx: ResolveContext, matched: str
) -> Tuple[Resolution, ...]:
    cn_provider = get_provider("CN")
    anchor_day = ctx.anchor.date()
    anchor_year = anchor_day.year

    upcoming: List[DateSegment] = []
    past: List[DateSegment] = []
    covered_any = False
    for year in (anchor_year - 1, anchor_year, anchor_year + 1):
        if cn_provider.covers(year):
            covered_any = True
        for segment in cn_provider.holiday_segments(expr.name, year):
            if segment.end >= anchor_day:
                upcoming.append(segment)
            else:
                past.append(segment)
    upcoming.sort(key=lambda segment: segment.start)

    if not covered_any:
        ctx.warn(
            "HOLIDAY_YEAR_NOT_COVERED",
            "no calendar data for {0} around {1}".format(expr.name, anchor_year),
            matched,
        )
        return ()

    chosen: List[DateSegment] = []
    if upcoming:
        chosen.append(upcoming[0])
    if ctx.options.include_past_candidates and past:
        chosen.append(max(past, key=lambda segment: segment.end))
    if not chosen:
        ctx.warn(
            "HOLIDAY_YEAR_NOT_COVERED",
            "no occurrence of {0} found near {1}".format(expr.name, anchor_year),
            matched,
        )
        return ()

    results: List[Resolution] = []
    for segment in chosen:
        results.append(_day_range(segment.start, segment.end + timedelta(days=1), ctx, matched))
    return tuple(results)


def _resolve_named_festival(
    expr: NamedFestival, ctx: ResolveContext, matched: str
) -> Tuple[Resolution, ...]:
    anchor_day = ctx.anchor.date()
    upcoming: List[date] = []
    for year in (anchor_day.year, anchor_day.year + 1):
        festival = festival_date(expr.key, year)
        if festival is not None and festival >= anchor_day:
            upcoming.append(festival)
    past: List[date] = []
    for year in (anchor_day.year - 1, anchor_day.year):
        festival = festival_date(expr.key, year)
        if festival is not None and festival < anchor_day:
            past.append(festival)

    dates: List[date] = []
    if upcoming:
        dates.append(min(upcoming))
    if ctx.options.include_past_candidates and past:
        dates.append(max(past))

    results: List[Resolution] = []
    for day in dates:
        if not ctx.provider.covers(day.year):
            ctx.warn(
                "CALENDAR_YEAR_NOT_COVERED",
                "calendar data missing for {0}".format(day.year),
                matched,
            )
        elif not ctx.provider.is_holiday(day):
            ctx.warn(
                "HOLIDAY_NOT_STATUTORY",
                "{0} is not a statutory holiday in {1}".format(expr.key, ctx.provider.country),
                matched,
            )
        results.append(_single_day_range(day, ctx, matched))
    return tuple(results)


def resolve_all(expr: Expr, ctx: ResolveContext, matched_text: str) -> Tuple[Resolution, ...]:
    """Resolve ``expr`` into zero, one or more :class:`Resolution` objects."""

    if isinstance(expr, CnHoliday):
        return _resolve_cn_holiday(expr, ctx, matched_text)
    if isinstance(expr, NamedFestival):
        return _resolve_named_festival(expr, ctx, matched_text)
    resolved = _resolve_one(expr, ctx, matched_text)
    return () if resolved is None else (resolved,)
