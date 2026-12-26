"""Serialization semantics: local-time second strings with inclusive day boundaries."""

from __future__ import annotations

import json

from temporal import CalendarMode, GranularityOption
from tests.helpers import day_end, day_range, day_start, first, parse


def test_response_envelope_and_json_serializable():
    data = parse("昨天")
    assert data["request_id"].startswith("req_")
    assert data["anchor_used"] == "2026-12-23 10:30:00"
    assert data["timezone"] == "Asia/Shanghai"
    assert set(data.keys()) >= {"request_id", "anchor_used", "timezone", "results", "warnings"}
    json.dumps(data, ensure_ascii=False)


def test_day_granularity_uses_second_precision_inclusive_bounds():
    item = first(parse("昨天"))
    assert item["granularity"] == "day"
    assert (item["start"], item["end"]) == ("2026-12-22 00:00:00", "2026-12-22 23:59:59")

    today = first(parse("今天"))
    assert (today["start"], today["end"]) == ("2026-12-23 00:00:00", "2026-12-23 23:59:59")

    week = first(parse("本周"))
    assert week["granularity"] == "day"
    assert (week["start"], week["end"]) == day_range("2026-12-21", "2026-12-27")


def test_datetime_granularity_end_is_half_open():
    item = first(parse("上午9点到下午5点"))
    assert item["granularity"] == "second"
    assert item["start"] == "2026-12-23 09:00:00"
    assert item["end"] == "2026-12-23 17:00:00"


def test_seconds_point_and_range_keep_second_precision():
    point = first(parse("15:30:45"))
    assert point["type"] == "point"
    assert point["granularity"] == "second"
    assert point["start"] == point["end"] == "2026-12-23 15:30:45"

    item = first(parse("今天八点十分30秒到下午2点30分"))
    assert item["type"] == "range"
    assert item["granularity"] == "second"
    assert item["start"] == "2026-12-23 08:10:30"
    assert item["end"] == "2026-12-23 14:30:00"


def test_point_has_equal_start_and_end():
    item = first(parse("下午三点"))
    assert item["type"] == "point"
    assert item["start"] == item["end"] == "2026-12-23 15:00:00"


def test_set_contains_top_level_bounds_and_segments():
    data = parse(
        "2026年2月13日到2026年2月25日",
        anchor="2026-02-10T10:00:00+08:00",
        calendar_mode=CalendarMode.WORKDAY_ONLY,
    )
    item = first(data)
    assert item["type"] == "set"
    assert item["start"] == day_start("2026-02-13")
    assert item["end"] == day_end("2026-02-25")
    assert item["segments"] == [
        {"start": day_start("2026-02-13"), "end": day_end("2026-02-14")},
        {"start": day_start("2026-02-24"), "end": day_end("2026-02-25")},
    ]
    assert item["granularity"] == "day"


def test_granularity_option_datetime_matches_auto_output():
    auto = first(parse("2026年12月25日"))
    explicit = first(parse("2026年12月25日", granularity=GranularityOption.DATETIME))
    expected = day_range("2026-12-25", "2026-12-25")
    assert (auto["start"], auto["end"]) == expected
    assert (explicit["start"], explicit["end"]) == expected
    assert explicit["granularity"] == "day"


def test_granularity_option_day_coarsens_datetime():
    item = first(parse("下午三点", granularity=GranularityOption.DAY))
    assert item["type"] == "range"
    assert item["granularity"] == "day"
    assert (item["start"], item["end"]) == day_range("2026-12-23", "2026-12-23")


def test_open_range_serializes_null_end():
    item = first(parse("明天起"))
    assert item["end"] is None
    assert item["start"] == day_start("2026-12-24")


def test_confidence_and_source_fields_present():
    item = first(parse("昨天早上"))
    assert 0.0 <= item["confidence"] <= 1.0
    assert item["confidence"] == 0.9
    assert item["source"] == "zh.day_period"
