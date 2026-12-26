"""Timezone handling, DST anomalies, validation and confidence warnings."""

from __future__ import annotations

import pytest

from temporal import ParseOptions, ParseRequest, parse_text
from temporal.errors import RequestValidationError
from tests.helpers import day_start, first, parse, warning_codes


def test_anchor_offset_mismatch_warns_and_converts():
    data = parse("昨天", anchor="2026-12-23T10:30:00+00:00", timezone="Asia/Shanghai")
    assert data["anchor_used"] == "2026-12-23 18:30:00"
    assert first(data)["start"] == day_start("2026-12-22")
    assert "ANCHOR_TIMEZONE_MISMATCH" in warning_codes(data)


def test_naive_anchor_is_interpreted_in_timezone():
    data = parse("今天", anchor="2026-12-23T10:30:00", timezone="Asia/Shanghai")
    assert data["anchor_used"] == "2026-12-23 10:30:00"
    assert "ANCHOR_TIMEZONE_MISMATCH" not in warning_codes(data)


def test_dst_nonexistent_local_time_shifted_with_warning():
    data = parse(
        "明天凌晨2点30分",
        anchor="2026-03-07T12:00:00-05:00",
        timezone="America/New_York",
    )
    item = first(data)
    assert item["start"] == "2026-03-08 03:30:00"
    assert item["end"] == "2026-03-08 03:30:00"
    assert "DST_NONEXISTENT_LOCAL_TIME" in warning_codes(data)


def test_dst_nonexistent_local_time_preserves_seconds():
    data = parse(
        "明天凌晨2点30分15秒",
        anchor="2026-03-07T12:00:00-05:00",
        timezone="America/New_York",
    )
    item = first(data)
    assert item["start"] == "2026-03-08 03:30:15"
    assert item["granularity"] == "second"
    assert "DST_NONEXISTENT_LOCAL_TIME" in warning_codes(data)


def test_dst_ambiguous_local_time_uses_fold_zero_with_warning():
    data = parse(
        "明天凌晨1点30分",
        anchor="2026-10-31T12:00:00-04:00",
        timezone="America/New_York",
    )
    item = first(data)
    assert item["start"] == "2026-11-01 01:30:00"
    assert "DST_AMBIGUOUS_LOCAL_TIME" in warning_codes(data)


def test_shanghai_has_no_dst_warnings():
    data = parse("下午三点")
    assert warning_codes(data) == []
    assert first(data)["start"] == "2026-12-23 15:00:00"


def test_low_confidence_kept_and_reported():
    data = parse("前几天", min_confidence=0.7)
    assert len(data["results"]) == 1
    warnings = [w for w in data["warnings"] if w["code"] == "LOW_CONFIDENCE"]
    assert len(warnings) == 1
    assert warnings[0]["matched_text"] == "前几天"
    assert warnings[0]["result_index"] == 0


def test_default_threshold_keeps_lowest_fuzzy_expression():
    data = parse("近几个月")
    assert len(data["results"]) == 1
    assert "LOW_CONFIDENCE" not in warning_codes(data)


@pytest.mark.parametrize(
    "request_kwargs,expected_code,expected_field",
    [
        ({"text": ""}, "INVALID_TEXT", "text"),
        ({"text": "   "}, "INVALID_TEXT", "text"),
        ({"text": "x" * 10001}, "TEXT_TOO_LONG", "text"),
        ({"text": "昨天", "anchor": "not-a-date"}, "INVALID_ANCHOR", "anchor"),
        ({"text": "昨天", "timezone": "Mars/Olympus"}, "INVALID_TIMEZONE", "timezone"),
        ({"text": "昨天", "language_hint": "fr"}, "INVALID_LANGUAGE_HINT", "language_hint"),
        ({"text": "昨天", "country": "XX"}, "UNSUPPORTED_COUNTRY", "country"),
        (
            {"text": "昨天", "options": ParseOptions(max_results=0)},
            "INVALID_OPTION",
            "options.max_results",
        ),
        (
            {"text": "昨天", "options": ParseOptions(max_results=51)},
            "INVALID_OPTION",
            "options.max_results",
        ),
        (
            {"text": "昨天", "options": ParseOptions(min_confidence=1.5)},
            "INVALID_OPTION",
            "options.min_confidence",
        ),
    ],
)
def test_request_validation_errors(request_kwargs, expected_code, expected_field):
    request = ParseRequest(**request_kwargs)
    with pytest.raises(RequestValidationError) as exc_info:
        parse_text(request)
    error = exc_info.value
    assert error.code == expected_code
    assert error.field == expected_field
    assert error.to_error()["error"]["code"] == expected_code
