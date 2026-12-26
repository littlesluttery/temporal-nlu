"""Calendar layer: CN statutory data, international rules and calendar modes."""

from __future__ import annotations

from datetime import date

import pytest

from temporal import CalendarMode, ParseRequest, parse_text
from temporal.calendar import get_provider
from temporal.calendar.intl import easter_sunday, nth_weekday
from temporal.errors import RequestValidationError
from temporal.models import DateSegment
from tests.helpers import day_end, day_range, day_start, first, parse, warning_codes


def test_cn_calendar_2026_spring_festival_and_makeup_days():
    cn = get_provider("CN")
    assert cn.is_holiday(date(2026, 2, 15))
    assert cn.is_holiday(date(2026, 2, 23))
    assert cn.holiday_name(date(2026, 2, 17)) == "春节"
    assert cn.is_workday(date(2026, 2, 14))  # make-up Saturday
    assert cn.is_workday(date(2026, 2, 28))  # make-up Saturday
    assert not cn.is_workday(date(2026, 2, 16))
    assert not cn.is_holiday(date(2026, 2, 14))


def test_cn_calendar_alias_for_combined_2025_holiday():
    cn = get_provider("CN")
    expected = (DateSegment(date(2025, 10, 1), date(2025, 10, 8)),)
    assert cn.holiday_segments("国庆节", 2025) == expected
    assert cn.holiday_segments("中秋节", 2025) == expected
    assert cn.is_holiday(date(2025, 10, 8))


def test_cn_calendar_coverage_and_fallback():
    cn = get_provider("CN")
    assert cn.covers(2024)
    assert cn.covers(2025)
    assert cn.covers(2026)
    assert not cn.covers(2027)
    assert cn.is_workday(date(2027, 1, 4))  # Monday fallback
    assert not cn.is_workday(date(2027, 1, 2))  # Saturday fallback


def test_documented_example_this_week_workdays():
    data = parse(
        "本周工作日里，把穿棕色上衣的人给我筛出来，一次拉20条。",
        calendar_mode=CalendarMode.WORKDAY_ONLY,
    )
    item = first(data)
    assert item["matched_text"] == "本周工作日"
    assert item["type"] == "range"
    assert item["start"] == day_start("2026-12-21")
    assert item["end"] == day_end("2026-12-25")
    assert item["granularity"] == "day"
    assert item["calendar_applied"] == {
        "mode": "workday_only",
        "country": "CN",
        "excluded_dates": [],
        "note": "该区间已按中国法定工作日历过滤",
    }
    assert data["warnings"] == []


def test_text_intent_applies_workday_filter_without_option():
    item = first(parse("本周工作日"))
    assert item["type"] == "range"
    assert item["start"] == day_start("2026-12-21")
    assert item["end"] == day_end("2026-12-25")
    assert item["calendar_applied"]["mode"] == "workday_only"


def test_calendar_gap_produces_set_and_excluded_dates():
    data = parse(
        "2026年2月13日到2026年2月25日",
        anchor="2026-02-10T10:00:00+08:00",
        calendar_mode=CalendarMode.WORKDAY_ONLY,
    )
    item = first(data)
    assert item["type"] == "set"
    assert item["segments"] == [
        {"start": day_start("2026-02-13"), "end": day_end("2026-02-14")},
        {"start": day_start("2026-02-24"), "end": day_end("2026-02-25")},
    ]
    applied = item["calendar_applied"]
    assert applied["excluded_dates"] == [
        "2026-02-15",
        "2026-02-16",
        "2026-02-17",
        "2026-02-18",
        "2026-02-19",
        "2026-02-20",
        "2026-02-21",
        "2026-02-22",
        "2026-02-23",
    ]


def test_workday_only_around_national_day():
    data = parse(
        "本周工作日",
        anchor="2026-10-01T10:00:00+08:00",
    )
    item = first(data)
    assert item["type"] == "range"
    assert item["start"] == day_start("2026-09-28")
    assert item["end"] == day_end("2026-09-30")
    assert "2026-10-01" in item["calendar_applied"]["excluded_dates"]


def test_empty_after_calendar_filter():
    data = parse(
        "今天",
        anchor="2026-10-01T10:00:00+08:00",
        calendar_mode=CalendarMode.WORKDAY_ONLY,
    )
    assert data["results"] == []
    assert "EMPTY_AFTER_CALENDAR_FILTER" in warning_codes(data)


def test_holiday_only_and_exclude_holidays():
    holiday_only = parse(
        "2026年9月28日到2026年10月4日",
        anchor="2026-09-01T10:00:00+08:00",
        calendar_mode=CalendarMode.HOLIDAY_ONLY,
    )
    item = first(holiday_only)
    assert item["type"] == "range"
    assert (item["start"], item["end"]) == day_range("2026-10-01", "2026-10-04")
    assert item["calendar_applied"]["excluded_dates"] == []

    exclude = parse(
        "2026年9月30日到2026年10月3日",
        anchor="2026-09-01T10:00:00+08:00",
        calendar_mode=CalendarMode.EXCLUDE_HOLIDAYS,
    )
    item = first(exclude)
    assert item["type"] == "range"
    assert (item["start"], item["end"]) == day_range("2026-09-30", "2026-09-30")
    assert item["calendar_applied"]["excluded_dates"] == [
        "2026-10-01",
        "2026-10-02",
        "2026-10-03",
    ]


def test_missing_calendar_year_warns_and_falls_back():
    data = parse(
        "本周工作日",
        anchor="2027-01-05T10:00:00+08:00",
        calendar_mode=CalendarMode.WORKDAY_ONLY,
    )
    item = first(data)
    assert item["start"] == day_start("2027-01-04")
    assert item["end"] == day_end("2027-01-08")
    assert "CALENDAR_YEAR_NOT_COVERED" in warning_codes(data)


def test_cn_holiday_names_resolve_from_annual_data():
    spring = first(parse("春节前要准备年货", anchor="2026-01-10T10:00:00+08:00"))
    assert spring["matched_text"] == "春节"
    assert (spring["start"], spring["end"]) == day_range("2026-02-15", "2026-02-23")
    assert spring["source"] == "zh.cn_holiday"

    national = first(parse("国庆节去哪玩", anchor="2026-09-01T10:00:00+08:00"))
    assert (national["start"], national["end"]) == day_range("2026-10-01", "2026-10-07")


def test_cn_holiday_include_past_candidates_adds_previous_occurrence():
    data = parse(
        "国庆节",
        anchor="2026-09-01T10:00:00+08:00",
        include_past_candidates=True,
    )
    assert [(item["start"], item["end"]) for item in data["results"]] == [
        day_range("2026-10-01", "2026-10-07"),
        day_range("2025-10-01", "2025-10-08"),
    ]


def test_cn_holiday_when_next_year_is_not_covered():
    data = parse("春节还没到", anchor="2026-12-23T10:30:00+08:00")
    assert data["results"] == []
    assert "HOLIDAY_YEAR_NOT_COVERED" in warning_codes(data)


def test_easter_computus_and_nth_weekday():
    assert easter_sunday(2024) == date(2024, 3, 31)
    assert easter_sunday(2025) == date(2025, 4, 20)
    assert easter_sunday(2026) == date(2026, 4, 5)
    assert easter_sunday(2027) == date(2027, 3, 28)
    assert nth_weekday(2026, 11, 3, 4) == date(2026, 11, 26)
    assert nth_weekday(2026, 5, 0, -1) == date(2026, 5, 25)


def test_international_festival_and_country_difference():
    us = get_provider("US")
    assert us.is_holiday(date(2026, 11, 26))
    assert not us.is_workday(date(2026, 11, 26))
    assert us.is_workday(date(2026, 11, 27))

    thanksgiving = parse(
        "Thanksgiving",
        anchor="2026-11-01T10:00:00-05:00",
        timezone="America/New_York",
        country="US",
        language_hint="en",
    )
    item = first(thanksgiving)
    assert (item["start"], item["end"]) == day_range("2026-11-26", "2026-11-26")
    assert "HOLIDAY_NOT_STATUTORY" not in warning_codes(thanksgiving)

    christmas_gb = parse(
        "Christmas",
        anchor="2026-12-20T10:00:00+00:00",
        timezone="Europe/London",
        country="GB",
        language_hint="en",
    )
    assert first(christmas_gb)["start"] == day_start("2026-12-25")
    assert "HOLIDAY_NOT_STATUTORY" not in warning_codes(christmas_gb)

    christmas_cn = parse(
        "Christmas", anchor="2026-12-20T10:00:00+08:00", country="CN", language_hint="en"
    )
    assert first(christmas_cn)["start"] == day_start("2026-12-25")
    assert "HOLIDAY_NOT_STATUTORY" in warning_codes(christmas_cn)


def test_easter_text_resolves_floating_date():
    data = parse(
        "Easter",
        anchor="2026-01-01T10:00:00+00:00",
        timezone="Europe/London",
        country="GB",
        language_hint="en",
    )
    item = first(data)
    assert (item["start"], item["end"]) == day_range("2026-04-05", "2026-04-05")
    assert "HOLIDAY_NOT_STATUTORY" in warning_codes(data)


def test_unsupported_country_raises_validation_error():
    request = ParseRequest(text="昨天", anchor="2026-12-23T10:30:00+08:00", country="XX")
    with pytest.raises(RequestValidationError) as exc_info:
        parse_text(request)
    assert exc_info.value.code == "UNSUPPORTED_COUNTRY"
