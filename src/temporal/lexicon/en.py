"""English lexicons shared by rule definitions."""

from __future__ import annotations

from typing import Dict, Tuple

RELATIVE_DAYS: Tuple[Tuple[str, int], ...] = (
    ("the day before yesterday", -2),
    ("the day after tomorrow", 2),
    ("day before yesterday", -2),
    ("day after tomorrow", 2),
    ("yesterday", -1),
    ("today", 0),
    ("tomorrow", 1),
)

PERIODS: Dict[str, str] = {
    "morning": "morning",
    "afternoon": "afternoon",
    "evening": "evening",
    "night": "night",
    "noon": "noon",
    "midnight": "midnight",
}

WEEK_WORDS: Dict[str, int] = {
    "last week": -1,
    "this week": 0,
    "next week": 1,
}

WEEKEND_WORDS: Dict[str, int] = {
    "last weekend": -1,
    "this weekend": 0,
    "next weekend": 1,
}

MONTH_WORDS: Dict[str, int] = {
    "last month": -1,
    "this month": 0,
    "next month": 1,
}

YEAR_WORDS: Dict[str, int] = {
    "last year": -1,
    "this year": 0,
    "next year": 1,
}

FESTIVALS: Dict[str, str] = {
    "christmas day": "christmas",
    "christmas": "christmas",
    "thanksgiving day": "thanksgiving",
    "thanksgiving": "thanksgiving",
    "easter sunday": "easter",
    "easter": "easter",
    "new year's day": "new_year",
    "new years day": "new_year",
    "new year": "new_year",
}
