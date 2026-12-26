"""Chinese time expressions from the standard definition table."""

from __future__ import annotations

import pytest

from temporal import WeekStartDay
from tests.helpers import day_end, day_range, day_start, first, parse, warning_codes


@pytest.mark.parametrize(
    "word,expected_start,expected_end,kind",
    [
        ("凌晨", "2026-12-23 00:00:00", "2026-12-23 05:00:00", "range"),
        ("清晨", "2026-12-23 05:00:00", "2026-12-23 08:00:00", "range"),
        ("早上", "2026-12-23 05:00:00", "2026-12-23 09:00:00", "range"),
        ("上午", "2026-12-23 08:00:00", "2026-12-23 12:00:00", "range"),
        ("中午", "2026-12-23 11:00:00", "2026-12-23 13:00:00", "range"),
        ("下午", "2026-12-23 13:00:00", "2026-12-23 18:00:00", "range"),
        ("傍晚", "2026-12-23 18:00:00", "2026-12-23 19:00:00", "range"),
        ("晚上", "2026-12-23 19:00:00", "2026-12-23 23:00:00", "range"),
        ("深夜", "2026-12-23 23:00:00", "2026-12-24 00:00:00", "range"),
        ("午夜", "2026-12-23 00:00:00", "2026-12-23 00:00:00", "point"),
    ],
)
def test_period_of_day_ranges(word, expected_start, expected_end, kind):
    data = parse("会议安排在{0}".format(word))
    item = first(data)
    assert item["matched_text"] == word
    assert item["type"] == kind
    assert item["start"] == expected_start
    assert item["end"] == expected_end
    assert item["granularity"] == "hour"


@pytest.mark.parametrize(
    "word,expected_date",
    [
        ("大前天", "2026-12-20"),
        ("前天", "2026-12-21"),
        ("昨天", "2026-12-22"),
        ("昨日", "2026-12-22"),
        ("今天", "2026-12-23"),
        ("今日", "2026-12-23"),
        ("明天", "2026-12-24"),
        ("明日", "2026-12-24"),
        ("后天", "2026-12-25"),
        ("大后天", "2026-12-26"),
        ("大大后天", "2026-12-27"),
    ],
)
def test_relative_days(word, expected_date):
    item = first(parse(word))
    assert item["matched_text"] == word
    assert item["type"] == "range"
    assert item["start"] == day_start(expected_date)
    assert item["end"] == day_end(expected_date)
    assert item["granularity"] == "day"


@pytest.mark.parametrize(
    "word,expected_start,expected_end",
    [
        ("上上周", "2026-12-07", "2026-12-13"),
        ("上周", "2026-12-14", "2026-12-20"),
        ("本周", "2026-12-21", "2026-12-27"),
        ("这周", "2026-12-21", "2026-12-27"),
        ("这一周", "2026-12-21", "2026-12-27"),
        ("下周", "2026-12-28", "2027-01-03"),
        ("上上周末", "2026-12-12", "2026-12-13"),
        ("上周末", "2026-12-19", "2026-12-20"),
        ("本周末", "2026-12-26", "2026-12-27"),
        ("这周末", "2026-12-26", "2026-12-27"),
        ("下周末", "2027-01-02", "2027-01-03"),
    ],
)
def test_relative_weeks(word, expected_start, expected_end):
    item = first(parse(word))
    assert item["matched_text"] == word
    assert item["start"] == day_start(expected_start)
    assert item["end"] == day_end(expected_end)
    assert item["granularity"] == "day"


def test_week_start_sunday():
    data = parse("本周", week_start_day=WeekStartDay.SUNDAY)
    item = first(data)
    assert item["start"] == day_start("2026-12-20")
    assert item["end"] == day_end("2026-12-26")

    weekend = first(parse("本周末", week_start_day=WeekStartDay.SUNDAY))
    assert weekend["start"] == day_start("2026-12-26")
    assert weekend["end"] == day_end("2026-12-27")


@pytest.mark.parametrize(
    "word,expected_start,expected_end",
    [
        ("上上个月", "2026-10-01", "2026-10-31"),
        ("上上月", "2026-10-01", "2026-10-31"),
        ("上个月", "2026-11-01", "2026-11-30"),
        ("上月", "2026-11-01", "2026-11-30"),
        ("本月", "2026-12-01", "2026-12-31"),
        ("这个月", "2026-12-01", "2026-12-31"),
        ("下个月", "2027-01-01", "2027-01-31"),
        ("下月", "2027-01-01", "2027-01-31"),
        ("月初", "2026-12-01", "2026-12-10"),
        ("月中", "2026-12-11", "2026-12-20"),
        ("月末", "2026-12-21", "2026-12-31"),
        ("月底", "2026-12-21", "2026-12-31"),
    ],
)
def test_relative_months(word, expected_start, expected_end):
    item = first(parse(word))
    assert item["matched_text"] == word
    assert item["start"] == day_start(expected_start)
    assert item["end"] == day_end(expected_end)


def test_month_across_year_and_leap_year():
    item = first(parse("上上个月", anchor="2026-01-15T10:00:00+08:00"))
    assert (item["start"], item["end"]) == day_range("2025-11-01", "2025-11-30")

    february = first(parse("本月", anchor="2028-02-15T10:00:00+08:00"))
    assert (february["start"], february["end"]) == day_range("2028-02-01", "2028-02-29")

    late = first(parse("月末", anchor="2028-02-15T10:00:00+08:00"))
    assert (late["start"], late["end"]) == day_range("2028-02-21", "2028-02-29")


@pytest.mark.parametrize(
    "word,expected_start,expected_end",
    [
        ("前年", "2024-01-01", "2024-12-31"),
        ("去年", "2025-01-01", "2025-12-31"),
        ("今年", "2026-01-01", "2026-12-31"),
        ("明年", "2027-01-01", "2027-12-31"),
        ("上半年", "2026-01-01", "2026-06-30"),
        ("下半年", "2026-07-01", "2026-12-31"),
        ("第一季度", "2026-01-01", "2026-03-31"),
        ("Q1", "2026-01-01", "2026-03-31"),
        ("q2", "2026-04-01", "2026-06-30"),
        ("第二季度", "2026-04-01", "2026-06-30"),
        ("第三季度", "2026-07-01", "2026-09-30"),
        ("Q3", "2026-07-01", "2026-09-30"),
        ("第四季度", "2026-10-01", "2026-12-31"),
        ("Q4", "2026-10-01", "2026-12-31"),
    ],
)
def test_relative_years(word, expected_start, expected_end):
    item = first(parse(word))
    assert item["matched_text"] == word
    assert item["start"] == day_start(expected_start)
    assert item["end"] == day_end(expected_end)


@pytest.mark.parametrize(
    "word,expected_start,expected_end",
    [
        ("前两天", "2026-12-20", "2026-12-22"),
        ("前两三天", "2026-12-20", "2026-12-22"),
        ("前几天", "2026-12-18", "2026-12-21"),
        ("前几日", "2026-12-18", "2026-12-21"),
        ("前几周", "2026-11-18", "2026-12-09"),
        ("前几个星期", "2026-11-18", "2026-12-09"),
        ("前几个月", "2026-07-26", "2026-10-24"),
        ("一两周前", "2026-12-02", "2026-12-16"),
        ("两三个月前", "2026-09-24", "2026-11-23"),
        ("一两年前", "2023-12-23", "2025-12-23"),
        ("近几天", "2026-12-18", "2026-12-23"),
        ("最近几天", "2026-12-18", "2026-12-23"),
        ("近几周", "2026-11-18", "2026-12-23"),
        ("最近几周", "2026-11-18", "2026-12-23"),
        ("近几个月", "2026-07-26", "2026-12-23"),
        ("最近几个月", "2026-07-26", "2026-12-23"),
        ("近半年", "2026-06-23", "2026-12-23"),
        ("最近半年", "2026-06-23", "2026-12-23"),
        ("近一年", "2025-12-23", "2026-12-23"),
        ("最近一年", "2025-12-23", "2026-12-23"),
    ],
)
def test_fuzzy_quantity_table(word, expected_start, expected_end):
    item = first(parse(word))
    assert item["matched_text"] == word
    assert item["start"] == day_start(expected_start)
    assert item["end"] == day_end(expected_end)
    assert item["granularity"] == "day"


def test_fuzzy_past_excludes_anchor_and_rolling_includes_anchor():
    past = first(parse("前几天"))
    rolling = first(parse("近几天"))
    assert past["end"] == day_end("2026-12-21")
    assert rolling["end"] == day_end("2026-12-23")
    assert past["end"] != rolling["end"]


@pytest.mark.parametrize(
    "word,expected_start,expected_end",
    [
        ("过去3天", "2026-12-20", "2026-12-23"),
        ("过去 2 周", "2026-12-09", "2026-12-23"),
        ("最近1个月", "2026-11-23", "2026-12-23"),
    ],
)
def test_past_n_window(word, expected_start, expected_end):
    item = first(parse(word))
    assert item["start"] == day_start(expected_start)
    assert item["end"] == day_end(expected_end)


@pytest.mark.parametrize(
    "word,expected_date",
    [
        ("三天前", "2026-12-20"),
        ("两天后", "2026-12-25"),
        ("3周前", "2026-12-02"),
        ("两个月前", "2026-10-23"),
        ("一年前", "2025-12-23"),
        ("两周前", "2026-12-09"),
    ],
)
def test_count_offsets(word, expected_date):
    item = first(parse(word))
    assert item["start"] == day_start(expected_date)
    assert item["end"] == day_end(expected_date)
    assert item["source"] == "zh.count_offset"


@pytest.mark.parametrize(
    "text,expected_start,expected_end,granularity",
    [
        ("下午三点", "2026-12-23 15:00:00", "2026-12-23 15:00:00", "hour"),
        ("上午9点", "2026-12-23 09:00:00", "2026-12-23 09:00:00", "hour"),
        ("晚上八点", "2026-12-23 20:00:00", "2026-12-23 20:00:00", "hour"),
        ("凌晨两点", "2026-12-23 02:00:00", "2026-12-23 02:00:00", "hour"),
        ("凌晨12点", "2026-12-23 00:00:00", "2026-12-23 00:00:00", "hour"),
        ("上午12点", "2026-12-23 12:00:00", "2026-12-23 12:00:00", "hour"),
        ("中午12点", "2026-12-23 12:00:00", "2026-12-23 12:00:00", "hour"),
        ("中午1点", "2026-12-23 13:00:00", "2026-12-23 13:00:00", "hour"),
        ("晚上12点", "2026-12-24 00:00:00", "2026-12-24 00:00:00", "hour"),
        ("下午三点半", "2026-12-23 15:30:00", "2026-12-23 15:30:00", "minute"),
        ("下午3点15分", "2026-12-23 15:15:00", "2026-12-23 15:15:00", "minute"),
        (
            "下午三点十五分三十秒",
            "2026-12-23 15:15:30",
            "2026-12-23 15:15:30",
            "second",
        ),
        (
            "下午2点30分30秒",
            "2026-12-23 14:30:30",
            "2026-12-23 14:30:30",
            "second",
        ),
        ("八点十分30秒", "2026-12-23 08:10:30", "2026-12-23 08:10:30", "second"),
        ("15:30", "2026-12-23 15:30:00", "2026-12-23 15:30:00", "minute"),
        ("15:30:45", "2026-12-23 15:30:45", "2026-12-23 15:30:45", "second"),
        (
            "2026年12月25日 14:00",
            "2026-12-25 14:00:00",
            "2026-12-25 14:00:00",
            "minute",
        ),
        (
            "2026年12月25日 14:00:30",
            "2026-12-25 14:00:30",
            "2026-12-25 14:00:30",
            "second",
        ),
        (
            "2026-12-25T14:00",
            "2026-12-25 14:00:00",
            "2026-12-25 14:00:00",
            "minute",
        ),
        (
            "2026-12-25T14:00:30",
            "2026-12-25 14:00:30",
            "2026-12-25 14:00:30",
            "second",
        ),
    ],
)
def test_clock_resolution(text, expected_start, expected_end, granularity):
    item = first(parse(text))
    assert item["type"] == "point"
    assert item["start"] == expected_start
    assert item["end"] == expected_end
    assert item["granularity"] == granularity


@pytest.mark.parametrize(
    "text,expected_start,expected_end,granularity",
    [
        (
            "上午9点到下午5点",
            "2026-12-23 09:00:00",
            "2026-12-23 17:00:00",
            "second",
        ),
        (
            "9:00-17:00",
            "2026-12-23 09:00:00",
            "2026-12-23 17:00:00",
            "second",
        ),
        (
            "晚上10点到凌晨2点",
            "2026-12-23 22:00:00",
            "2026-12-24 02:00:00",
            "second",
        ),
        (
            "今天八点十分30秒到下午2点30分",
            "2026-12-23 08:10:30",
            "2026-12-23 14:30:00",
            "second",
        ),
        (
            "今天八点到下午两点",
            "2026-12-23 08:00:00",
            "2026-12-23 14:00:00",
            "second",
        ),
        (
            "8:10:30-14:30:00",
            "2026-12-23 08:10:30",
            "2026-12-23 14:30:00",
            "second",
        ),
        (
            "下午2点30分到晚上10点15分45秒",
            "2026-12-23 14:30:00",
            "2026-12-23 22:15:45",
            "second",
        ),
        (
            "晚上11点30分到凌晨0点15分30秒",
            "2026-12-23 23:30:00",
            "2026-12-24 00:15:30",
            "second",
        ),
    ],
)
def test_time_range_resolution(text, expected_start, expected_end, granularity):
    item = first(parse(text))
    assert item["type"] == "range"
    assert item["start"] == expected_start
    assert item["end"] == expected_end
    assert item["granularity"] == granularity


def test_sentence_ignores_non_time_filter_and_pagination_text():
    data = parse("今天八点十分30秒到下午2点30分，把穿棕色上衣的人给我筛出来，一次拉20条。")
    assert len(data["results"]) == 1
    item = data["results"][0]
    assert item["matched_text"] == "今天八点十分30秒到下午2点30分"
    assert item["type"] == "range"
    assert item["start"] == "2026-12-23 08:10:30"
    assert item["end"] == "2026-12-23 14:30:00"
    assert item["granularity"] == "second"
    assert item["source"] == "zh.day_time_range"
    assert data["warnings"] == []


def test_day_time_range_uses_explicit_date_not_anchor_day():
    item = first(parse("2026年12月25日 08:10:30到14:30"))
    assert item["type"] == "range"
    assert item["start"] == "2026-12-25 08:10:30"
    assert item["end"] == "2026-12-25 14:30:00"
    assert item["granularity"] == "second"


def test_bare_chinese_clock_rejects_ambiguous_non_time_context():
    for text in ("八点到公司开会", "三点意见都同意", "下午三点"):
        data = parse(text)
        matched = [item["matched_text"] for item in data["results"]]
        assert "八点" not in matched
        assert "三点" not in matched or matched == ["下午三点"]


def test_invalid_seconds_do_not_produce_partial_clock():
    data = parse("三点十分60秒")
    assert data["results"] == []

    with_period = parse("下午三点十分60秒")
    assert all(item["granularity"] != "second" for item in with_period["results"])
    assert [item["matched_text"] for item in with_period["results"]] == ["下午"]


@pytest.mark.parametrize(
    "text,expected_start,expected_end",
    [
        ("昨天早上", "2026-12-22 05:00:00", "2026-12-22 09:00:00"),
        ("前天晚上", "2026-12-21 19:00:00", "2026-12-21 23:00:00"),
        ("明天下午", "2026-12-24 13:00:00", "2026-12-24 18:00:00"),
        ("今天午夜", "2026-12-23 00:00:00", "2026-12-23 00:00:00"),
    ],
)
def test_day_plus_period_intersection(text, expected_start, expected_end):
    item = first(parse(text))
    assert item["start"] == expected_start
    assert item["end"] == expected_end
    assert item["granularity"] == "hour"


def test_absolute_dates():
    for text in ("2026年12月25日", "2026-12-25", "12月25日"):
        item = first(parse(text))
        assert item["type"] == "range"
        assert item["start"] == day_start("2026-12-25")
        assert item["end"] == day_end("2026-12-25")
        assert item["granularity"] == "day"

    invalid = parse("2026-02-30")
    assert invalid["results"] == []


@pytest.mark.parametrize(
    "text,expected_start,expected_end,matched",
    [
        ("昨天到后天", "2026-12-22", "2026-12-25", "昨天到后天"),
        ("12月24日到12月26日", "2026-12-24", "2026-12-26", "12月24日到12月26日"),
        (
            "2026年12月25日到2026年12月28日",
            "2026-12-25",
            "2026-12-28",
            "2026年12月25日到2026年12月28日",
        ),
    ],
)
def test_day_ranges(text, expected_start, expected_end, matched):
    item = first(parse(text))
    assert item["matched_text"] == matched
    assert item["type"] == "range"
    assert item["start"] == day_start(expected_start)
    assert item["end"] == day_end(expected_end)


@pytest.mark.parametrize(
    "text,expected_start,expected_matched",
    [
        ("明天起", "2026-12-24", "明天起"),
        ("从下周开始安排", "2026-12-28", "从下周开始"),
        ("下周开始执行", "2026-12-28", "下周开始"),
    ],
)
def test_open_ranges(text, expected_start, expected_matched):
    data = parse(text)
    item = first(data)
    assert item["matched_text"] == expected_matched
    assert item["type"] == "range"
    assert item["start"] == day_start(expected_start)
    assert item["end"] is None
    assert "OPEN_INTERVAL" in warning_codes(data)


def test_multiple_expressions_preserve_order_and_limit():
    data = parse("昨天早上和前天晚上都加班了")
    assert [item["matched_text"] for item in data["results"]] == ["昨天早上", "前天晚上"]

    truncated = parse("昨天 今天 明天 后天 大后天", max_results=3)
    assert [item["matched_text"] for item in truncated["results"]] == ["昨天", "今天", "明天"]
    assert "MAX_RESULTS_TRUNCATED" in warning_codes(truncated)


def test_fullwidth_characters_keep_original_text_and_offsets():
    data = parse("下午３点开会")
    item = first(data)
    assert item["matched_text"] == "下午３点"
    assert item["start"] == "2026-12-23 15:00:00"
