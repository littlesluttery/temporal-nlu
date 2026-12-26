"""Priority and overlap resolution rules from section 17."""

from __future__ import annotations

from temporal import CalendarMode
from tests.helpers import day_start, parse


def test_explicit_datetime_wins_over_parts():
    data = parse("2026年12月25日 14:00 开会")
    assert len(data["results"]) == 1
    item = data["results"][0]
    assert item["matched_text"] == "2026年12月25日 14:00"
    assert item["start"] == "2026-12-25 14:00:00"
    assert item["type"] == "point"


def test_clock_with_period_wins_over_period_alone():
    data = parse("下午三点")
    assert len(data["results"]) == 1
    item = data["results"][0]
    assert item["matched_text"] == "下午三点"
    assert item["start"] == "2026-12-23 15:00:00"


def test_day_and_period_compose_into_intersection():
    data = parse("昨天早上")
    assert len(data["results"]) == 1
    item = data["results"][0]
    assert item["matched_text"] == "昨天早上"
    assert item["start"] == "2026-12-22 05:00:00"
    assert item["end"] == "2026-12-22 09:00:00"


def test_day_clock_composition_beats_parts():
    data = parse("明天下午三点提醒我")
    assert len(data["results"]) == 1
    item = data["results"][0]
    assert item["matched_text"] == "明天下午三点"
    assert item["start"] == "2026-12-24 15:00:00"


def test_workday_suffix_beats_plain_week():
    data = parse("本周工作日", calendar_mode=CalendarMode.WORKDAY_ONLY)
    assert len(data["results"]) == 1
    item = data["results"][0]
    assert item["matched_text"] == "本周工作日"
    assert item["source"] == "zh.workday"
    assert item["calendar_applied"]["mode"] == "workday_only"


def test_time_range_beats_individual_clocks():
    data = parse("上午9点到下午5点")
    assert len(data["results"]) == 1
    item = data["results"][0]
    assert item["matched_text"] == "上午9点到下午5点"
    assert item["type"] == "range"


def test_day_time_range_beats_parts():
    data = parse("今天八点十分30秒到下午2点30分，把穿棕色上衣的人给我筛出来，一次拉20条。")
    assert len(data["results"]) == 1
    item = data["results"][0]
    assert item["matched_text"] == "今天八点十分30秒到下午2点30分"
    assert item["start"] == "2026-12-23 08:10:30"
    assert item["end"] == "2026-12-23 14:30:00"
    assert item["granularity"] == "second"
    assert item["source"] == "zh.day_time_range"


def test_open_range_beats_base_day():
    data = parse("明天起开始执行")
    assert len(data["results"]) == 1
    item = data["results"][0]
    assert item["matched_text"] == "明天起"
    assert item["end"] is None


def test_separate_non_overlapping_expressions_both_survive():
    data = parse("昨天和2026年12月25日")
    matched = [item["matched_text"] for item in data["results"]]
    assert matched == ["昨天", "2026年12月25日"]


def test_precise_offset_beats_fuzzy_text():
    data = parse("三天前和前几天")
    matched = [item["matched_text"] for item in data["results"]]
    assert matched == ["三天前", "前几天"]
    assert data["results"][0]["start"] == day_start("2026-12-20")
    assert data["results"][0]["type"] == "range"
    assert data["results"][1]["start"] == day_start("2026-12-18")
