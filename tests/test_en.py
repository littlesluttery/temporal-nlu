"""Baseline English rule pack coverage."""

from __future__ import annotations

import pytest

from tests.helpers import day_end, day_range, day_start, first, parse


@pytest.mark.parametrize(
    "text,expected_date",
    [
        ("yesterday", "2026-12-22"),
        ("today", "2026-12-23"),
        ("tomorrow", "2026-12-24"),
        ("the day before yesterday", "2026-12-21"),
        ("the day after tomorrow", "2026-12-25"),
    ],
)
def test_relative_days_en(text, expected_date):
    item = first(parse(text))
    assert item["matched_text"] == text
    assert (item["start"], item["end"]) == day_range(expected_date, expected_date)
    assert item["granularity"] == "day"


@pytest.mark.parametrize(
    "text,expected_start,expected_end",
    [
        ("last week", "2026-12-14", "2026-12-20"),
        ("this week", "2026-12-21", "2026-12-27"),
        ("next week", "2026-12-28", "2027-01-03"),
        ("last weekend", "2026-12-19", "2026-12-20"),
        ("this weekend", "2026-12-26", "2026-12-27"),
        ("next weekend", "2027-01-02", "2027-01-03"),
        ("last month", "2026-11-01", "2026-11-30"),
        ("this month", "2026-12-01", "2026-12-31"),
        ("next month", "2027-01-01", "2027-01-31"),
        ("last year", "2025-01-01", "2025-12-31"),
        ("this year", "2026-01-01", "2026-12-31"),
        ("next year", "2027-01-01", "2027-12-31"),
    ],
)
def test_relative_calendar_units_en(text, expected_start, expected_end):
    item = first(parse(text))
    assert (item["start"], item["end"]) == day_range(expected_start, expected_end)


@pytest.mark.parametrize(
    "text,expected_start,expected_end,kind",
    [
        ("morning", "2026-12-23 05:00:00", "2026-12-23 12:00:00", "range"),
        ("afternoon", "2026-12-23 12:00:00", "2026-12-23 18:00:00", "range"),
        ("evening", "2026-12-23 18:00:00", "2026-12-23 22:00:00", "range"),
        ("night", "2026-12-23 22:00:00", "2026-12-24 00:00:00", "range"),
        ("noon", "2026-12-23 12:00:00", "2026-12-23 12:00:00", "point"),
        ("midnight", "2026-12-23 00:00:00", "2026-12-23 00:00:00", "point"),
    ],
)
def test_periods_en(text, expected_start, expected_end, kind):
    item = first(parse(text))
    assert item["type"] == kind
    assert (item["start"], item["end"]) == (expected_start, expected_end)


@pytest.mark.parametrize(
    "text,expected_start,expected_end,granularity",
    [
        ("3 PM", "2026-12-23 15:00:00", "2026-12-23 15:00:00", "hour"),
        ("12 AM", "2026-12-23 00:00:00", "2026-12-23 00:00:00", "hour"),
        ("12 PM", "2026-12-23 12:00:00", "2026-12-23 12:00:00", "hour"),
        ("3:30 pm", "2026-12-23 15:30:00", "2026-12-23 15:30:00", "minute"),
        (
            "3:30:45 pm",
            "2026-12-23 15:30:45",
            "2026-12-23 15:30:45",
            "second",
        ),
        ("15:00", "2026-12-23 15:00:00", "2026-12-23 15:00:00", "minute"),
        ("15:30:45", "2026-12-23 15:30:45", "2026-12-23 15:30:45", "second"),
    ],
)
def test_clocks_en(text, expected_start, expected_end, granularity):
    item = first(parse(text))
    assert item["type"] == "point"
    assert (item["start"], item["end"]) == (expected_start, expected_end)
    assert item["granularity"] == granularity


def test_from_to_range_en():
    data = parse("Let's meet from 9 AM to 5 PM tomorrow")
    results = data["results"]
    assert len(results) == 2
    time_range = results[0]
    assert time_range["matched_text"] == "from 9 AM to 5 PM"
    assert time_range["type"] == "range"
    assert time_range["start"] == "2026-12-23 09:00:00"
    assert time_range["end"] == "2026-12-23 17:00:00"
    assert time_range["source"] == "en.time_range"
    assert time_range["granularity"] == "second"
    assert results[1]["matched_text"] == "tomorrow"


def test_day_time_range_with_seconds_en():
    data = parse("today from 8:10:30 to 14:30")
    assert len(data["results"]) == 1
    item = data["results"][0]
    assert item["matched_text"] == "today from 8:10:30 to 14:30"
    assert item["type"] == "range"
    assert item["start"] == "2026-12-23 08:10:30"
    assert item["end"] == "2026-12-23 14:30:00"
    assert item["granularity"] == "second"
    assert item["source"] == "en.day_time_range"


def test_day_plus_period_en():
    item = first(parse("Yesterday morning we shipped it"))
    assert item["matched_text"] == "Yesterday morning"
    assert item["start"] == "2026-12-22 05:00:00"
    assert item["end"] == "2026-12-22 12:00:00"


def test_past_n_en():
    item = first(parse("past 3 days"))
    assert (item["start"], item["end"]) == day_range("2026-12-20", "2026-12-23")
    assert item["source"] == "en.past_n"


def test_case_insensitive_and_matched_text_preserved():
    item = first(parse("YESTERDAY"))
    assert item["matched_text"] == "YESTERDAY"
    assert item["start"] == day_start("2026-12-22")
    assert item["end"] == day_end("2026-12-22")
