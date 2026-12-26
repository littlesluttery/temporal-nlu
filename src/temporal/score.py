"""Deterministic confidence scores used by rule packs and composers."""

from __future__ import annotations

ABSOLUTE_DATETIME = 0.98
ABSOLUTE_DATE = 0.98
ABSOLUTE_MONTH_DAY = 0.95
RELATIVE_DAY = 0.95
RELATIVE_WEEK = 0.95
RELATIVE_MONTH = 0.95
RELATIVE_MONTH_PART = 0.92
RELATIVE_YEAR = 0.95
RELATIVE_YEAR_PART = 0.93
PERIOD = 0.88
CLOCK = 0.95
CLOCK_WITH_PERIOD = 0.92
CLOCK_CN_BARE = 0.92
COUNT_OFFSET = 0.90
PAST_N = 0.85
CN_HOLIDAY = 0.90
NAMED_FESTIVAL = 0.85

COMPOSED_DAY_PERIOD = 0.90
COMPOSED_DAY_CLOCK = 0.93
COMPOSED_TIME_RANGE = 0.93
COMPOSED_DAY_TIME_RANGE = 0.94
COMPOSED_WORKDAY = 0.92
OPEN_RANGE_PENALTY = 0.02

FUZZY_SCORES = {
    "前两天": 0.72,
    "前两三天": 0.68,
    "前几天": 0.65,
    "前几日": 0.65,
    "前几周": 0.65,
    "前几个星期": 0.65,
    "前几个月": 0.60,
    "一两周前": 0.65,
    "两三个月前": 0.60,
    "一两年前": 0.65,
    "近几天": 0.65,
    "最近几天": 0.65,
    "近几周": 0.60,
    "最近几周": 0.60,
    "近几个月": 0.55,
    "最近几个月": 0.55,
    "近半年": 0.65,
    "最近半年": 0.65,
    "近一年": 0.70,
    "最近一年": 0.70,
}

DEFAULT_MIN_CONFIDENCE = 0.5
