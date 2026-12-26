"""Chinese rule pack.

Rules are declarative regexes paired with small builders that emit AST nodes.
Composition across adjacent atoms happens in :mod:`temporal.rules.composers`.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Callable, List, Optional, Tuple

from .. import score
from ..ast_nodes import (
    AbsoluteDay,
    Clock,
    CnHoliday,
    CountOffset,
    DayWithClock,
    Expr,
    FuzzyRange,
    MonthRange,
    PeriodOfDay,
    RelativeDay,
    WeekRange,
    YearRange,
)
from ..lexicon import zh as lexicon
from ..lexicon.schema import alternation
from ..models import Granularity
from ..numerals import parse_chinese_number
from .base import RegexRule, Rule, compile_pattern

_NUMBER = r"\d{1,2}|[零〇一二两三四五六七八九十]+"
_PERIODS = alternation(lexicon.PERIODS)
_CLOCK_PERIODS = alternation(
    ("凌晨", "清晨", "早上", "上午", "中午", "下午", "傍晚", "晚上", "深夜", "午夜")
)
_COUNT_NUMBER = r"\d+|[一二两三四五六七八九十百]+"
_UNIT = alternation(lexicon.UNIT_WORDS)

_CLOCK_TAIL = (
    r"(?:(?P<half>半)"
    r"|(?P<mi>{0})\s*分(?:\s*(?P<sec>{0})\s*秒)?"
    r"|(?P<sec_only>{0})\s*秒"
    r"|(?P<minute_no_unit>\d{{1,2}}))?"
).format(_NUMBER)
_BARE_CLOCK_PATTERN = r"(?<!\d)(?P<h>" + _NUMBER + r")\s*[点时]" + _CLOCK_TAIL + r"(?!\d)"
_PERIOD_CLOCK_PATTERN = (
    r"(?P<period>"
    + _CLOCK_PERIODS
    + r")\s*(?P<h>"
    + _NUMBER
    + r")\s*[点时]"
    + _CLOCK_TAIL
    + r"(?!\d)"
)
_DAY_SUFFIX = re.compile(
    r"(?:(?:"
    + alternation(lexicon.RELATIVE_DAYS)
    + r")|\d{4}年\d{1,2}月\d{1,2}[日号]?|\d{1,2}月\d{1,2}[日号]|\d{4}-\d{1,2}-\d{1,2})\s*$"
)
_RANGE_CONTINUATION = re.compile(
    r"^\s*(?:到|至|~|～|—|–|-)\s*(?:(?:"
    + _CLOCK_PERIODS
    + r")\s*)?(?:(?:\d{1,2}|[零〇一二两三四五六七八九十]+)\s*[点时]|\d{1,2}[:：]\d{2})"
)


def apply_period(period: Optional[str], hour: int) -> Optional[Tuple[int, int]]:
    """Resolve an optional Chinese period word plus clock hour.

    Returns ``(hour24, day_shift)`` or ``None`` when the combination is invalid.
    """

    if hour < 0 or hour > 23:
        return None
    if period is None:
        return hour, 0

    if period == "凌晨":
        if hour == 12:
            return 0, 0
        return hour, 0
    if period in ("清晨", "早上", "上午"):
        if hour == 12:
            return 12, 0
        if 1 <= hour <= 11:
            return hour, 0
        return None
    if period == "中午":
        if hour == 12:
            return 12, 0
        if 1 <= hour <= 10:
            return hour + 12, 0
        if hour in (11, 13):
            return hour, 0
        return None
    if period in ("下午", "傍晚"):
        if hour == 12:
            return 12, 0
        if 1 <= hour <= 11:
            return hour + 12, 0
        if 13 <= hour <= 23:
            return hour, 0
        return None
    if period == "晚上":
        if hour == 12:
            return 0, 1
        if 1 <= hour <= 11:
            return hour + 12, 0
        if 13 <= hour <= 23:
            return hour, 0
        return None
    if period == "深夜":
        if hour == 12:
            return 0, 1
        if 0 <= hour <= 5:
            return hour, 0
        if 6 <= hour <= 11:
            return hour + 12, 0
        if 13 <= hour <= 23:
            return hour, 0
        return None
    if period == "午夜":
        if hour in (0, 12):
            return 0, 0
        return None
    return None


def _valid_date(year: int, month: int, day: int) -> Optional[AbsoluteDay]:
    try:
        date(year, month, day)
    except ValueError:
        return None
    return AbsoluteDay(year, month, day)


def _build_iso_datetime(match: re.Match) -> Optional[Expr]:
    day_expr = _valid_date(int(match.group("y")), int(match.group("mo")), int(match.group("d")))
    hour, minute = int(match.group("h")), int(match.group("mi"))
    second_raw = match.group("s")
    second = int(second_raw) if second_raw is not None else 0
    if day_expr is None or not (0 <= hour <= 23 and 0 <= minute <= 59 and 0 <= second <= 59):
        return None
    precision = Granularity.SECOND if second_raw is not None else Granularity.MINUTE
    return DayWithClock(day_expr, Clock(hour, minute, second, precision))


def _build_cn_date(match: re.Match) -> Optional[Expr]:
    return _valid_date(int(match.group("y")), int(match.group("mo")), int(match.group("d")))


def _build_iso_date(match: re.Match) -> Optional[Expr]:
    return _valid_date(int(match.group("y")), int(match.group("mo")), int(match.group("d")))


def _build_month_day(match: re.Match) -> Optional[Expr]:
    month, day = int(match.group("mo")), int(match.group("d"))
    if not (1 <= month <= 12 and 1 <= day <= 31):
        return None
    return AbsoluteDay(None, month, day)


def _build_relative_day(match: re.Match) -> Optional[Expr]:
    offset = lexicon.RELATIVE_DAYS.get(match.group(0))
    return None if offset is None else RelativeDay(offset)


def _build_week(match: re.Match) -> Optional[Expr]:
    offset = lexicon.WEEK_WORDS.get(match.group(1))
    return None if offset is None else WeekRange(offset, "full")


def _build_weekend(match: re.Match) -> Optional[Expr]:
    offset = lexicon.WEEKEND_WORDS.get(match.group(1))
    return None if offset is None else WeekRange(offset, "weekend")


def _build_month(match: re.Match) -> Optional[Expr]:
    offset = lexicon.MONTH_WORDS.get(match.group(1))
    return None if offset is None else MonthRange(offset, "full")


def _build_month_part(match: re.Match) -> Optional[Expr]:
    part = lexicon.MONTH_PARTS.get(match.group(1))
    return None if part is None else MonthRange(0, part)


def _build_year(match: re.Match) -> Optional[Expr]:
    offset = lexicon.YEAR_WORDS.get(match.group(1))
    return None if offset is None else YearRange(offset, "full")


def _build_year_part(match: re.Match) -> Optional[Expr]:
    part = lexicon.YEAR_PARTS.get(match.group(1))
    return None if part is None else YearRange(0, part)


def _build_quarter_cn(match: re.Match) -> Optional[Expr]:
    part = lexicon.QUARTER_WORDS.get(match.group("q"))
    return None if part is None else YearRange(0, part)


def _build_quarter_code(match: re.Match) -> Optional[Expr]:
    return YearRange(0, "q{0}".format(match.group("n")))


def _build_period(match: re.Match) -> Expr:
    return PeriodOfDay(match.group(0))


def _clock_from_match(match: re.Match, period: Optional[str]) -> Optional[Clock]:
    hour = parse_chinese_number(match.group("h"))
    if hour is None:
        return None
    minute = 0
    second = 0
    precision = Granularity.HOUR
    if match.group("half"):
        minute = 30
        precision = Granularity.MINUTE
    elif match.group("mi") is not None:
        parsed_minute = parse_chinese_number(match.group("mi"))
        if parsed_minute is None or parsed_minute > 59:
            return None
        minute = parsed_minute
        precision = Granularity.MINUTE
        second_raw = match.group("sec")
        if second_raw is not None:
            parsed_second = parse_chinese_number(second_raw)
            if parsed_second is None or parsed_second > 59:
                return None
            second = parsed_second
            precision = Granularity.SECOND
    elif match.group("sec_only") is not None:
        parsed_second = parse_chinese_number(match.group("sec_only"))
        if parsed_second is None or parsed_second > 59:
            return None
        second = parsed_second
        precision = Granularity.SECOND
    elif match.group("minute_no_unit") is not None:
        minute = int(match.group("minute_no_unit"))
        if minute > 59:
            return None
        precision = Granularity.MINUTE
    resolved = apply_period(period, hour)
    if resolved is None:
        return None
    hour24, day_shift = resolved
    return Clock(hour24, minute, second, precision, day_shift)


def _build_period_clock(match: re.Match) -> Optional[Expr]:
    return _clock_from_match(match, match.group("period"))


def _build_bare_clock(match: re.Match) -> Optional[Expr]:
    clock = _clock_from_match(match, None)
    if clock is None:
        return None
    if clock.precision is Granularity.HOUR:
        prefix = match.string[: match.start()]
        suffix = match.string[match.end() :]
        if _DAY_SUFFIX.search(prefix) is None and _RANGE_CONTINUATION.match(suffix) is None:
            return None
    return clock


def _build_colon_clock(match: re.Match) -> Optional[Expr]:
    hour, minute = int(match.group("h")), int(match.group("m"))
    if minute > 59:
        return None
    second_raw = match.group("s")
    second = int(second_raw) if second_raw is not None else 0
    if second > 59:
        return None
    precision = Granularity.SECOND if second_raw is not None else Granularity.MINUTE
    period = match.group("period")
    if period is None:
        if hour > 23:
            return None
        return Clock(hour, minute, second, precision)
    resolved = apply_period(period, hour)
    if resolved is None:
        return None
    hour24, day_shift = resolved
    return Clock(hour24, minute, second, precision, day_shift)


def _build_count_offset(match: re.Match) -> Optional[Expr]:
    count = parse_chinese_number(match.group("n"))
    unit = lexicon.UNIT_WORDS.get(match.group("unit"))
    if count is None or unit is None:
        return None
    direction = "past" if match.group("dir") in ("前", "之前", "以前") else "future"
    return CountOffset(count, unit, direction)


def _build_fuzzy_word(word: str) -> Callable[[re.Match], Optional[Expr]]:
    def build(_match: re.Match) -> Optional[Expr]:
        return FuzzyRange(word)

    return build


def _build_past_n(match: re.Match) -> Optional[Expr]:
    count = parse_chinese_number(match.group("n"))
    unit = lexicon.UNIT_WORDS.get(match.group("unit"))
    if count is None or unit is None:
        return None
    return FuzzyRange("past_n", count, unit)


def _build_cn_holiday(match: re.Match) -> Optional[Expr]:
    name = lexicon.CN_HOLIDAY_ALIASES.get(match.group(0))
    return None if name is None else CnHoliday(name)


def _build_rules() -> Tuple[Rule, ...]:
    rules: List[Rule] = []

    # Absolute dates and datetimes.
    rules.append(
        RegexRule(
            "zh.absolute_datetime",
            "zh",
            102,
            score.ABSOLUTE_DATETIME,
            compile_pattern(
                r"(?<!\d)(?P<y>\d{4})-(?P<mo>\d{1,2})-(?P<d>\d{1,2})"
                r"[T ](?P<h>\d{1,2}):(?P<mi>\d{2})(?::(?P<s>\d{2}))?(?!\d)"
            ),
            _build_iso_datetime,
        )
    )
    rules.append(
        RegexRule(
            "zh.absolute_date",
            "zh",
            100,
            score.ABSOLUTE_DATE,
            compile_pattern(r"(?<!\d)(?P<y>\d{4})年(?P<mo>\d{1,2})月(?P<d>\d{1,2})[日号]?"),
            _build_cn_date,
        )
    )
    rules.append(
        RegexRule(
            "zh.absolute_date",
            "zh",
            100,
            score.ABSOLUTE_DATE,
            compile_pattern(r"(?<!\d)(?P<y>\d{4})-(?P<mo>\d{1,2})-(?P<d>\d{1,2})(?![\d:])"),
            _build_iso_date,
        )
    )
    rules.append(
        RegexRule(
            "zh.absolute_month_day",
            "zh",
            99,
            score.ABSOLUTE_MONTH_DAY,
            compile_pattern(r"(?<!\d)(?<!年)(?P<mo>\d{1,2})月(?P<d>\d{1,2})[日号]"),
            _build_month_day,
        )
    )

    # Relative day / week / month / year expressions.
    rules.append(
        RegexRule(
            "zh.relative_day",
            "zh",
            88,
            score.RELATIVE_DAY,
            compile_pattern("({0})".format(alternation(lexicon.RELATIVE_DAYS))),
            _build_relative_day,
        )
    )
    rules.append(
        RegexRule(
            "zh.relative_week",
            "zh",
            88,
            score.RELATIVE_WEEK,
            compile_pattern("({0})".format(alternation(lexicon.WEEK_WORDS))),
            _build_week,
        )
    )
    rules.append(
        RegexRule(
            "zh.relative_week",
            "zh",
            88,
            score.RELATIVE_WEEK,
            compile_pattern("({0})".format(alternation(lexicon.WEEKEND_WORDS))),
            _build_weekend,
        )
    )
    rules.append(
        RegexRule(
            "zh.relative_month",
            "zh",
            88,
            score.RELATIVE_MONTH,
            compile_pattern("({0})".format(alternation(lexicon.MONTH_WORDS))),
            _build_month,
        )
    )
    rules.append(
        RegexRule(
            "zh.month_part",
            "zh",
            88,
            score.RELATIVE_MONTH_PART,
            compile_pattern("({0})".format(alternation(lexicon.MONTH_PARTS))),
            _build_month_part,
        )
    )
    rules.append(
        RegexRule(
            "zh.relative_year",
            "zh",
            88,
            score.RELATIVE_YEAR,
            compile_pattern("({0})".format(alternation(lexicon.YEAR_WORDS))),
            _build_year,
        )
    )
    rules.append(
        RegexRule(
            "zh.year_part",
            "zh",
            88,
            score.RELATIVE_YEAR_PART,
            compile_pattern("({0})".format(alternation(lexicon.YEAR_PARTS))),
            _build_year_part,
        )
    )
    rules.append(
        RegexRule(
            "zh.quarter",
            "zh",
            88,
            score.RELATIVE_YEAR_PART,
            compile_pattern(r"第(?P<q>[一二三四])季度"),
            _build_quarter_cn,
        )
    )
    rules.append(
        RegexRule(
            "zh.quarter",
            "zh",
            88,
            score.RELATIVE_YEAR_PART,
            compile_pattern(r"(?<![A-Za-z0-9])[Qq](?P<n>[1-4])(?![A-Za-z0-9])"),
            _build_quarter_code,
        )
    )

    # Periods of day and clocks.
    rules.append(
        RegexRule(
            "zh.period",
            "zh",
            84,
            score.PERIOD,
            compile_pattern("({0})".format(_PERIODS)),
            _build_period,
        )
    )
    rules.append(
        RegexRule(
            "zh.period_clock",
            "zh",
            94,
            score.CLOCK_WITH_PERIOD,
            compile_pattern(_PERIOD_CLOCK_PATTERN),
            _build_period_clock,
        )
    )
    rules.append(
        RegexRule(
            "zh.clock_cn",
            "zh",
            93,
            score.CLOCK_CN_BARE,
            compile_pattern(_BARE_CLOCK_PATTERN),
            _build_bare_clock,
        )
    )
    rules.append(
        RegexRule(
            "zh.clock_colon",
            "zh",
            94,
            score.CLOCK,
            compile_pattern(
                r"(?<!\d)(?:(?P<period>{periods})\s*)?"
                r"(?P<h>\d{{1,2}})[:：](?P<m>\d{{2}})(?:[:：](?P<s>\d{{2}}))?(?!\d)".format(
                    periods=_CLOCK_PERIODS
                )
            ),
            _build_colon_clock,
        )
    )

    # Precise offsets and fuzzy quantity expressions.
    rules.append(
        RegexRule(
            "zh.count_offset",
            "zh",
            86,
            score.COUNT_OFFSET,
            compile_pattern(
                r"(?P<n>{number})\s*(?P<unit>{unit})\s*(?P<dir>之前|之后|以前|以后|前|后)".format(
                    number=_COUNT_NUMBER, unit=_UNIT
                )
            ),
            _build_count_offset,
        )
    )
    rules.append(
        RegexRule(
            "zh.past_n",
            "zh",
            84,
            score.PAST_N,
            compile_pattern(
                r"(?:过去|最近)\s*(?P<n>{number})\s*(?P<unit>{unit})".format(
                    number=_COUNT_NUMBER, unit=_UNIT
                )
            ),
            _build_past_n,
        )
    )
    for word in lexicon.FUZZY_WORDS:
        rules.append(
            RegexRule(
                "zh.fuzzy",
                "zh",
                82,
                score.FUZZY_SCORES[word],
                compile_pattern(re.escape(word)),
                _build_fuzzy_word(word),
            )
        )

    # Chinese statutory holiday names.
    holiday_pattern = "({0})".format(alternation(lexicon.CN_HOLIDAY_ALIASES))
    rules.append(
        RegexRule(
            "zh.cn_holiday",
            "zh",
            90,
            score.CN_HOLIDAY,
            compile_pattern(holiday_pattern),
            _build_cn_holiday,
        )
    )
    return tuple(rules)


RULES: Tuple[Rule, ...] = _build_rules()
